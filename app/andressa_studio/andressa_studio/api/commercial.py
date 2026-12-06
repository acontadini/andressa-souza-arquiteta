import json
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import add_days, get_url, now_datetime, today

from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import (
    missing_final_requirements,
)
from andressa_studio.domain import split_installments


def _contact(docname):
    return frappe.get_doc("Contato Andressa", docname)


@frappe.whitelist()
def create_proposal(contact):
    frappe.db.sql(
        'SELECT name FROM `tabContato Andressa` WHERE name = %s FOR UPDATE',
        contact,
    )
    source = _contact(contact)
    existing = frappe.get_all(
        "Proposta Andressa",
        filters={"contact": source.name, "status": "Rascunho"},
        fields=["name"],
        order_by="creation desc",
        limit_page_length=1,
    )
    if existing:
        return {"name": existing[0].name, "reused": True}

    proposal = frappe.new_doc("Proposta Andressa")
    proposal.contact = source.name
    proposal.project_type = source.desired_service
    proposal.project_location = source.city
    proposal.project_summary = source.notes
    proposal.proposal_date = today()
    proposal.valid_until = add_days(today(), 15)
    proposal.insert()
    return {"name": proposal.name, "reused": False}


@frappe.whitelist()
def mark_proposal_sent(proposal):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    if doc.status != "Rascunho":
        frappe.throw(_("Somente propostas em rascunho podem ser enviadas."))
    missing = missing_final_requirements(doc)
    if missing:
        frappe.throw(_("Complete a proposta antes de enviar: {0}.").format(", ".join(missing)))
    doc.status = "Enviada"
    doc.save()
    return proposal_context(doc.name)


@frappe.whitelist()
def register_acceptance(proposal):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    if doc.status not in ("Enviada", "Aceita"):
        frappe.throw(_("A proposta precisa estar enviada antes do aceite."))
    if doc.status != "Aceita":
        doc.status = "Aceita"
        doc.accepted_at = now_datetime()
        doc.accepted_ip = frappe.local.request_ip
        doc.save(ignore_permissions=True)
    return {"name": doc.name, "accepted_at": doc.accepted_at}


@frappe.whitelist(allow_guest=True)
def public_proposal(token):
    name = frappe.db.get_value("Proposta Andressa", {"acceptance_token": token}, "name")
    if not name:
        frappe.throw(_("Link de proposta inválido."), frappe.PermissionError)
    doc = frappe.get_doc("Proposta Andressa", name)
    contact = frappe.get_doc("Contato Andressa", doc.contact)
    installments = max(1, int(doc.installments or 1))
    installment_values = (
        [float(v) for v in split_installments(doc.total_amount, installments)]
        if (doc.total_amount or 0) > 0
        else []
    )
    return {
        "name": doc.name,
        "client_name": contact.contact_name,
        "project_title": doc.get("project_title") or doc.get("project_type") or contact.desired_service or "Projeto de Arquitetura",
        "project_location": doc.get("project_location") or contact.city or "",
        "project_summary": doc.get("project_summary") or "",
        "valid_until": doc.valid_until,
        "estimated_days": doc.estimated_days,
        "total_amount": doc.total_amount,
        "installments": installments,
        "installment_values": installment_values,
        "currency": frappe.defaults.get_global_default("currency") or "BRL",
        "scope": [{"item_name": row.item_name, "description": row.description} for row in doc.scope if row.included],
        "status": doc.status,
    }


@frappe.whitelist(allow_guest=True)
def accept_public_proposal(token):
    name = frappe.db.get_value("Proposta Andressa", {"acceptance_token": token}, "name")
    if not name:
        frappe.throw(_("Link de proposta inválido."), frappe.PermissionError)
    return register_acceptance(name)


@frappe.whitelist()
def proposal_context(proposal):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    contact = _contact(doc.contact)
    public_site_url = (frappe.conf.get("public_site_url") or get_url()).rstrip("/")
    link = f"{public_site_url}/aceite-proposta?token={quote(doc.acceptance_token)}"
    text = quote(f"Olá, {contact.contact_name}! Sua proposta {doc.name} está pronta. Veja o PDF e registre o aceite aqui: {link}")
    phone = ''.join(ch for ch in (contact.whatsapp or '') if ch.isdigit())
    if phone and not phone.startswith('55'):
        phone = '55' + phone
    missing = missing_final_requirements(doc)
    encoded_name = quote(doc.name)
    return {
        "acceptance_url": link,
        "whatsapp_url": f"https://wa.me/{phone}?text={text}" if phone else None,
        "print_url": f"/printview?doctype=Proposta%20Andressa&name={encoded_name}&format=Proposta%20Andressa",
        "pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?doctype=Proposta%20Andressa&name={encoded_name}&format=Proposta%20Andressa",
        "status": doc.status,
        "is_complete": not missing,
        "missing_requirements": missing,
    }


@frappe.whitelist()
def prepare_contract(proposal):
    source = frappe.get_doc("Proposta Andressa", proposal)
    if source.status != "Aceita":
        frappe.throw(_("Registre o aceite da proposta antes de preparar o contrato."))
    if source.contract:
        return {"name": source.contract}
    contact = _contact(source.contact)
    contract = frappe.new_doc("Contrato Andressa")
    contract.update({
        "proposal": source.name,
        "contact": contact.name,
        "status": "Rascunho",
        "client_name": contact.contact_name,
        "whatsapp": contact.whatsapp,
        "email": contact.email,
        "city": contact.city,
        "contract_date": today(),
        "total_amount": source.total_amount,
        "entry_amount": split_installments(source.total_amount, source.installments)[0],
    })
    values = split_installments(source.total_amount, source.installments)
    for index, amount in enumerate(values, 1):
        contract.append("installments", {
            "installment_number": index,
            "description": "Entrada" if index == 1 else f"Parcela {index}",
            "due_date": add_days(today(), 7 + (index - 1) * 30),
            "amount": amount,
            "is_entry": 1 if index == 1 else 0,
            "status": "Pendente",
        })
    contract.insert()
    source.db_set("contract", contract.name)
    source.db_set("status", "Contrato preparado")
    return {"name": contract.name}


@frappe.whitelist()
def mark_contract_generated(contract):
    doc = frappe.get_doc("Contrato Andressa", contract)
    if doc.status == "Rascunho":
        doc.status = "Gerado"
        doc.save()
    return {"name": doc.name, "status": doc.status}


def _ensure_customer(doc):
    if doc.customer:
        return doc.customer
    existing = frappe.db.get_value("Customer", {"customer_name": doc.client_name}, "name")
    if existing:
        return existing
    customer = frappe.new_doc("Customer")
    customer.customer_name = doc.client_name
    customer.customer_type = "Individual"
    customer.customer_group = frappe.db.get_single_value("Selling Settings", "customer_group") or "All Customer Groups"
    customer.territory = frappe.db.get_single_value("Selling Settings", "territory") or "All Territories"
    if hasattr(customer, "tax_id"):
        customer.tax_id = doc.cpf
    customer.insert(ignore_permissions=True)
    return customer.name


def _ensure_entry_invoice(doc, customer):
    if doc.entry_invoice:
        return doc.entry_invoice
    entry = next(row for row in doc.installments if row.is_entry)
    company = frappe.defaults.get_user_default("Company") or frappe.defaults.get_global_default("company")
    if not company:
        frappe.throw(_("A empresa padrão do ERPNext não foi configurada."))
    invoice = frappe.new_doc("Sales Invoice")
    invoice.customer = customer
    invoice.company = company
    invoice.posting_date = doc.signed_on
    invoice.due_date = entry.due_date
    invoice.append("items", {"item_code": "ASA-SERVICO", "qty": 1, "rate": doc.entry_amount})
    invoice.remarks = f"Entrada do contrato {doc.name}"
    invoice.insert(ignore_permissions=True)
    invoice.submit()
    return invoice.name


@frappe.whitelist()
def mark_signed(contract, signed_contract_pdf, signed_on):
    doc = frappe.get_doc("Contrato Andressa", contract)
    if doc.signed_on:
        return {"name": doc.name, "customer": doc.customer, "invoice": doc.entry_invoice}
    if doc.status not in ("Gerado", "Enviado", "Aguardando assinatura"):
        frappe.throw(_("Gere o contrato antes de registrar a assinatura."))
    if not signed_contract_pdf or not signed_on:
        frappe.throw(_("Anexe o contrato assinado e informe a data real da assinatura."))
    doc.signed_on = signed_on
    doc.signed_contract_pdf = signed_contract_pdf
    customer = _ensure_customer(doc)
    invoice = _ensure_entry_invoice(doc, customer)
    doc.db_set({
        "signed_contract_pdf": signed_contract_pdf,
        "signed_on": signed_on,
        "customer": customer,
        "entry_invoice": invoice,
        "status": "Aguardando entrada",
        "entry_received": 0,
        "entry_balance": doc.entry_amount,
    })
    frappe.db.set_value("Contato Andressa", doc.contact, "status", "Convertido em cliente")
    return {"name": doc.name, "customer": customer, "invoice": invoice}


@frappe.whitelist()
def contract_context(contract):
    doc = frappe.get_doc("Contrato Andressa", contract)
    entry = next((row for row in doc.installments if row.is_entry), None)
    due = entry.due_date if entry else None
    phone = ''.join(ch for ch in (doc.whatsapp or '') if ch.isdigit())
    if phone and not phone.startswith('55'):
        phone = '55' + phone
    message = quote(f"Olá, {doc.client_name}. Lembrete: a entrada do contrato {doc.name} vence em {frappe.utils.formatdate(due)}. Saldo: {frappe.utils.fmt_money(doc.entry_balance)}.")
    return {
        "status": doc.status,
        "signed": bool(doc.signed_on),
        "due_date": due,
        "reminder_due": bool(due and not doc.reminder_completed_on and frappe.utils.getdate(today()) <= frappe.utils.getdate(due) <= frappe.utils.add_days(today(), 3)),
        "whatsapp_url": f"https://wa.me/{phone}?text={message}" if phone else None,
        "pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?doctype=Contrato%20Andressa&name={quote(doc.name)}&format=Contrato%20Andressa",
    }


@frappe.whitelist()
def complete_reminder(contract):
    frappe.db.set_value("Contrato Andressa", contract, "reminder_completed_on", today())
    return {"completed_on": today()}
