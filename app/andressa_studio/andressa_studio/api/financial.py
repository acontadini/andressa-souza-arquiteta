import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate, today

from andressa_studio.domain import payment_state, reminder_due


def _invoice_paid(invoice_name):
    if not invoice_name:
        return 0.0, 0.0
    invoice = frappe.get_doc("Sales Invoice", invoice_name)
    return flt(invoice.grand_total), flt(invoice.outstanding_amount)


def _sync_contract(contract_name):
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
    frappe.db.set_value("Contrato Andressa", doc.name, {
        "entry_received": float(state["received"]),
        "entry_balance": float(state["balance"]),
        "status": status,
    }, update_modified=False)
    entry = next((row for row in doc.installments if row.is_entry), None)
    if entry:
        frappe.db.set_value("Parcela Contrato", entry.name, "status", state["status"], update_modified=False)
    return state


@frappe.whitelist()
def receipt_context(contract):
    doc = frappe.get_doc("Contrato Andressa", contract)
    if not doc.signed_on or not doc.entry_invoice:
        frappe.throw(_("Registre a assinatura antes do recebimento."))
    state = _sync_contract(doc.name)
    modes = frappe.get_all("Mode of Payment", filters={"enabled": 1}, pluck="name")
    return {
        **{key: float(value) if key != "status" else value for key, value in state.items()},
        "currency": frappe.defaults.get_global_default("currency") or "BRL",
        "posting_date": today(),
        "payment_methods": modes or ["PIX", "Transferência", "Dinheiro"],
    }


@frappe.whitelist()
def register_receipt(contract, amount, posting_date=None, mode_of_payment="PIX", reference_no=None):
    from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

    doc = frappe.get_doc("Contrato Andressa", contract)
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
    frappe.db.commit()
    state = _sync_contract(doc.name)
    return {"payment_entry": payment.name, **{key: float(value) if key != "status" else value for key, value in state.items()}}


@frappe.whitelist()
def receivables():
    rows = frappe.get_all(
        "Contrato Andressa",
        filters={"signed_on": ["is", "set"]},
        fields=["name", "client_name", "whatsapp", "status", "entry_amount", "entry_received", "entry_balance", "entry_invoice", "project"],
        order_by="modified desc",
    )
    result = []
    for row in rows:
        state = _sync_contract(row.name)
        doc = frappe.get_doc("Contrato Andressa", row.name)
        entry = next((r for r in doc.installments if r.is_entry), None)
        due_date = entry.due_date if entry else None
        result.append({
            **row,
            "due_date": due_date,
            "entry_received": float(state["received"]),
            "entry_balance": float(state["balance"]),
            "payment_status": state["status"],
            "reminder_due": reminder_due(str(due_date) if due_date else None, getdate(today()), bool(doc.reminder_completed_on)),
        })
    return result


@frappe.whitelist()
def create_project(contract):
    doc = frappe.get_doc("Contrato Andressa", contract)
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
