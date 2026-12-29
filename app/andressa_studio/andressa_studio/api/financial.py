from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import flt, formatdate, getdate, nowdate, today

from andressa_studio.domain import payment_state, reminder_due


def _format_brl(value):
    amount = float(value or 0)
    formatted = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def _require_write(doc):
    if not frappe.has_permission("Contrato Andressa", "write", doc):
        frappe.throw(_("Você não tem permissão para esta ação."), frappe.PermissionError)


def _invoice_paid(invoice_name):
    if not invoice_name:
        return 0.0, 0.0
    invoice = frappe.get_doc("Sales Invoice", invoice_name)
    return flt(invoice.grand_total), flt(invoice.outstanding_amount)


def _sync_contract(contract_name, persist=True):
    doc = frappe.get_doc("Contrato Andressa", contract_name)
    expected = flt(doc.entry_amount)
    if doc.entry_invoice:
        total, outstanding = _invoice_paid(doc.entry_invoice)
        received = max(total - outstanding, 0)
    else:
        received = flt(doc.entry_received)
    state = payment_state(expected, received)
    status = doc.status
    if doc.signed_on and state["balance"] == 0 and not doc.project:
        status = "Entrada quitada"
    elif doc.signed_on and state["balance"] > 0:
        status = "Aguardando entrada"
    if persist:
        frappe.db.set_value("Contrato Andressa", doc.name, {
            "entry_received": float(state["received"]),
            "entry_balance": float(state["balance"]),
            "status": status,
        }, update_modified=False)
        entry = next((row for row in doc.installments if row.is_entry), None)
        if entry:
            frappe.db.set_value("Parcela Contrato", entry.name, "status", state["status"], update_modified=False)
    return state


@frappe.whitelist(methods=["GET", "POST"])
def receipt_context(contract: str):
    doc = frappe.get_doc("Contrato Andressa", contract)
    if not frappe.has_permission("Contrato Andressa", "read", doc):
        frappe.throw(_("Você não tem permissão para esta ação."), frappe.PermissionError)
    if not doc.signed_on or not doc.entry_invoice:
        frappe.throw(_("Registre a assinatura antes do recebimento."))
    state = _sync_contract(doc.name, persist=False)
    modes = frappe.get_all("Mode of Payment", filters={"enabled": 1}, pluck="name")
    return {
        **{key: float(value) if key != "status" else value for key, value in state.items()},
        "currency": frappe.defaults.get_global_default("currency") or "BRL",
        "posting_date": today(),
        "payment_methods": modes or ["PIX", "Transferência", "Dinheiro"],
    }


@frappe.whitelist(methods=["POST"])
def register_receipt(contract: str, amount: float, posting_date: str | None = None, mode_of_payment: str = "PIX", reference_no: str | None = None):
    from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

    doc = frappe.get_doc("Contrato Andressa", contract)
    _require_write(doc)
    if not doc.signed_on or not doc.entry_invoice:
        frappe.throw(_("Registre a assinatura antes do recebimento."))
    state = _sync_contract(doc.name)
    amount = flt(amount)
    if amount <= 0:
        frappe.throw(_("O valor recebido deve ser maior que zero."))
    if amount - float(state["balance"]) > 0.01:
        frappe.throw(_("O recebimento não pode superar o saldo da entrada."))
    if reference_no:
        duplicate = frappe.db.exists("Payment Entry", {"reference_no": reference_no, "docstatus": 1})
        if duplicate:
            return {"payment_entry": duplicate, "duplicate": True, **receipt_context(contract)}
    payment = get_payment_entry("Sales Invoice", doc.entry_invoice)
    payment.posting_date = posting_date or today()
    payment.mode_of_payment = mode_of_payment
    payment.paid_amount = amount
    payment.received_amount = amount
    payment.reference_no = reference_no or f"{doc.name}-{frappe.generate_hash(length=8)}"
    payment.reference_date = payment.posting_date
    for row in payment.references:
        if row.reference_doctype == "Sales Invoice" and row.reference_name == doc.entry_invoice:
            row.allocated_amount = amount
    payment.insert(ignore_permissions=True)
    payment.submit()
    state = _sync_contract(doc.name)
    return {"payment_entry": payment.name, **{key: float(value) if key != "status" else value for key, value in state.items()}}


@frappe.whitelist(methods=["GET", "POST"])
def receivables():
    contracts = frappe.get_all(
        "Contrato Andressa",
        filters={"signed_on": ["is", "set"]},
        fields=["name", "client_name", "whatsapp", "status", "entry_amount", "entry_received", "entry_balance", "entry_invoice", "project"],
        order_by="modified desc",
    )
    result = []
    for contract in contracts:
        entry_state = _sync_contract(contract.name, persist=False)
        doc = frappe.get_doc("Contrato Andressa", contract.name)
        phone = ''.join(ch for ch in (doc.whatsapp or '') if ch.isdigit())
        if phone and not phone.startswith('55'):
            phone = '55' + phone
        for term in doc.installments:
            is_entry = bool(term.is_entry)
            if is_entry:
                received = float(entry_state["received"])
                balance = float(entry_state["balance"])
                status = entry_state["status"]
            else:
                received = float(term.amount) if term.status == "Quitada" else 0.0
                balance = max(float(term.amount) - received, 0.0)
                status = term.status
            due = reminder_due(
                str(term.due_date) if term.due_date else None,
                getdate(today()),
                bool(term.reminder_completed_on),
            ) and status != "Quitada"
            message = quote(
                f"Olá, {doc.client_name}. Lembrete: {term.description.lower()} do contrato {doc.name} "
                f"vence em {formatdate(term.due_date)}. Valor: {_format_brl(term.amount)}."
            )
            result.append({
                "contract": doc.name,
                "installment": term.name,
                "installment_number": term.installment_number,
                "description": term.description,
                "client_name": doc.client_name,
                "due_date": term.due_date,
                "expected": float(term.amount),
                "received": received,
                "balance": balance,
                "payment_status": status,
                "reminder_due": due,
                "whatsapp_url": f"https://wa.me/{phone}?text={message}" if phone else None,
                "project": doc.project,
            })
    return sorted(result, key=lambda row: (str(row["due_date"] or "9999-12-31"), row["contract"], row["installment_number"]))


@frappe.whitelist(methods=["POST"])
def create_project(contract: str):
    doc = frappe.get_doc("Contrato Andressa", contract)
    _require_write(doc)
    state = _sync_contract(doc.name)
    if not doc.signed_on:
        frappe.throw(_("O contrato precisa estar assinado."))
    if state["balance"] > 0:
        frappe.throw(_("O projeto só pode ser iniciado após a quitação integral da entrada."))
    if doc.project:
        return {"name": doc.project}
    project = frappe.new_doc("Project")
    project.project_name = f"{doc.client_name} · {doc.name}"
    project.customer = doc.customer
    project.status = "Open"
    project.expected_start_date = doc.service_start_date or today()
    project.insert(ignore_permissions=True)
    frappe.db.set_value("Contrato Andressa", doc.name, {"project": project.name, "status": "Projeto iniciado"})
    return {"name": project.name}


def refresh_financial_statuses():
    for name in frappe.get_all("Contrato Andressa", filters={"signed_on": ["is", "set"]}, pluck="name"):
        try:
            _sync_contract(name)
        except Exception:
            frappe.log_error(frappe.get_traceback(), f"Atualização financeira: {name}")
