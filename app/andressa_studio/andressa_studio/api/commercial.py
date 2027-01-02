import json
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import add_days, cint, formatdate, get_url, getdate, now_datetime, today

from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import (
    missing_final_requirements,
)
from andressa_studio.andressa_studio.doctype.contrato_andressa.contrato_andressa import (
    missing_contract_data,
)
from andressa_studio.domain import acceptance_code, is_public_site_url


def _format_brl(value):
    amount = float(value or 0)
    formatted = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def _contact(docname):
    return frappe.get_doc("Contato Andressa", docname)


def _require(doctype, ptype, doc=None):
    if not frappe.has_permission(doctype, ptype, doc):
        frappe.throw(_("Você não tem permissão para esta ação."), frappe.PermissionError)


def _proposal_by_token(token):
    # O token precisa ser texto: um filtro estruturado (lista/dict) casaria
    # com outra proposta e abriria o aceite público para qualquer um.
    if not isinstance(token, str) or not token.strip():
        frappe.throw(_("Link de proposta inválido."), frappe.PermissionError)
    name = frappe.db.get_value("Proposta Andressa", {"acceptance_token": token}, "name")
    if not name:
        frappe.throw(_("Link de proposta inválido."), frappe.PermissionError)
    return name


@frappe.whitelist(methods=["POST"])
def create_proposal(contact: str):
    _require("Proposta Andressa", "create")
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
    if source.notes:
        proposal.briefing = proposal.briefing or source.notes
        proposal.client_needs = proposal.client_needs or source.notes
    proposal.proposal_date = today()
    proposal.valid_until = add_days(today(), 15)
    proposal.insert()
    return {"name": proposal.name, "reused": False}


def _sent_pdf_filename(doc):
    return f"Proposta-{doc.name}.pdf"


def _existing_sent_pdf(doc):
    return frappe.db.get_value(
        "File",
        {
            "attached_to_doctype": "Proposta Andressa",
            "attached_to_name": doc.name,
            "file_name": _sent_pdf_filename(doc),
        },
        ["name", "file_url"],
        as_dict=True,
    )


def _attach_sent_pdf(doc):
    """Gera o PDF final uma única vez e anexa à proposta.

    É o documento que o cliente recebeu e aprovou: fica guardado na proposta
    para resgate fácil, sem depender de regenerar depois.
    """
    existing = _existing_sent_pdf(doc)
    if existing:
        return existing
    from frappe.utils.file_manager import save_file

    content = frappe.get_print(
        "Proposta Andressa",
        doc.name,
        "Proposta Andressa",
        as_pdf=True,
        pdf_generator="wkhtmltopdf",
    )
    saved = save_file(
        _sent_pdf_filename(doc),
        content,
        "Proposta Andressa",
        doc.name,
        is_private=1,
    )
    return {"name": saved.name, "file_url": saved.file_url}


@frappe.whitelist(methods=["POST"])
def ensure_sent_pdf(proposal: str):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    _require("Proposta Andressa", "write", doc)
    if doc.status == "Rascunho":
        frappe.throw(_("O PDF final só é anexado depois que a proposta é enviada."))
    return _attach_sent_pdf(doc)


@frappe.whitelist(methods=["POST"])
def mark_proposal_sent(proposal: str):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    _require("Proposta Andressa", "write", doc)
    if doc.status != "Rascunho":
        frappe.throw(_("Somente propostas em rascunho podem ser enviadas."))
    missing = missing_final_requirements(doc)
    if missing:
        frappe.throw(_("Complete a proposta antes de enviar: {0}.").format(", ".join(missing)))
    doc.status = "Enviada"
    doc.save()
    _attach_sent_pdf(doc)
    return proposal_context(doc.name)


@frappe.whitelist(methods=["POST"])
def create_revision(proposal: str):
    """Nova proposta em rascunho a partir de uma já enviada (que está congelada)."""
    source = frappe.get_doc("Proposta Andressa", proposal)
    _require("Proposta Andressa", "write", source)
    if source.status == "Rascunho":
        frappe.throw(_("A proposta ainda é rascunho e pode ser editada diretamente."))
    revision = frappe.copy_doc(source)
    revision.status = "Rascunho"
    revision.accepted_at = None
    revision.accepted_ip = None
    revision.contract = None
    revision.proposal_date = today()
    revision.valid_until = add_days(today(), 15)
    revision.entry_due_date = today()
    revision.insert()
    return {"name": revision.name}


@frappe.whitelist(methods=["POST"])
def register_acceptance(proposal: str):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    if frappe.session.user != "Guest":
        _require("Proposta Andressa", "write", doc)
    if doc.status not in ("Enviada", "Aceita"):
        frappe.throw(_("A proposta precisa estar enviada antes do aceite."))
    if doc.status != "Aceita":
        doc.status = "Aceita"
        doc.accepted_at = now_datetime()
        doc.accepted_ip = frappe.local.request_ip
        doc.save(ignore_permissions=True)
    try:
        _attach_sent_pdf(doc)
    except Exception:
        # O aceite não pode travar por causa do anexo; o botão de baixar
        # gera e anexa na primeira vez que for usado.
        frappe.log_error(title="Falha ao anexar PDF aprovado", message=frappe.get_traceback())
    return {"name": doc.name, "accepted_at": doc.accepted_at}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def public_proposal(token: str):
    name = _proposal_by_token(token)
    doc = frappe.get_doc("Proposta Andressa", name)
    if doc.status not in ("Enviada", "Aceita", "Contrato preparado"):
        frappe.throw(_("Link de proposta indisponível."), frappe.PermissionError)
    contact = frappe.get_doc("Contato Andressa", doc.contact)
    schedule = [
        {
            "number": row.installment_number,
            "description": row.description,
            "due_date": row.due_date,
            "amount": row.amount,
            "is_entry": bool(row.is_entry),
        }
        for row in (doc.payment_schedule or [])
    ]
    return {
        "name": doc.name,
        "client_name": contact.contact_name,
        "project_title": doc.get("project_title") or doc.get("project_type") or contact.desired_service or "Projeto de Arquitetura",
        "project_type": doc.get("project_type") or "",
        "project_location": doc.get("project_location") or contact.city or "",
        "project_area": doc.get("project_area") or "",
        "project_summary": doc.get("project_summary") or "",
        "briefing": doc.get("briefing") or "",
        "client_needs": doc.get("client_needs") or "",
        "project_priorities": doc.get("project_priorities") or "",
        "valid_until": doc.valid_until,
        "estimated_days": doc.estimated_days,
        "total_amount": doc.total_amount,
        "installments": len(schedule),
        "payment_schedule": schedule,
        "payment_notes": doc.get("payment_notes") or "",
        "revision_terms": doc.get("revision_terms") or "",
        "approval_terms": doc.get("approval_terms") or "",
        "not_included": doc.get("not_included") or "",
        "delivery_terms": doc.get("delivery_terms") or "",
        "currency": frappe.defaults.get_global_default("currency") or "BRL",
        "scope": [{"item_name": row.item_name, "description": row.description} for row in doc.scope if row.included],
        "status": doc.status,
    }


@frappe.whitelist(allow_guest=True, methods=["POST"])
def accept_public_proposal(token: str):
    return register_acceptance(_proposal_by_token(token))


@frappe.whitelist(methods=["GET", "POST"])
def proposal_context(proposal: str):
    doc = frappe.get_doc("Proposta Andressa", proposal)
    _require("Proposta Andressa", "read", doc)
    contact = _contact(doc.contact)
    public_site_url = (frappe.conf.get("public_site_url") or get_url()).rstrip("/")
    code = acceptance_code(doc.acceptance_token)
    # Sem URL pública (instalação local), nenhum link de aceite vai para o
    # cliente: o aceite é pelo botão do PDF, que abre o WhatsApp.
    link = (
        f"{public_site_url}/aceite-proposta?token={quote(doc.acceptance_token or '')}"
        if doc.acceptance_token and is_public_site_url(public_site_url)
        else None
    )
    text = quote(
        f"Olá, {contact.contact_name}! Segue a proposta {doc.name} "
        f"({_format_brl(doc.total_amount)}), em PDF nesta conversa. "
        f"Para aceitar, toque em \u201cAceitar pelo WhatsApp\u201d na última página do PDF "
        f"ou responda ACEITO com o código de conferência {code}."
    )
    phone = ''.join(ch for ch in (contact.whatsapp or '') if ch.isdigit())
    if phone and not phone.startswith('55'):
        phone = '55' + phone
    missing = missing_final_requirements(doc)
    encoded_name = quote(doc.name)
    return {
        "acceptance_url": link,
        "acceptance_code": code,
        "sent_pdf_url": (_existing_sent_pdf(doc) or {}).get("file_url"),
        "whatsapp_url": f"https://wa.me/{phone}?text={text}" if phone else None,
        "print_url": f"/printview?doctype=Proposta%20Andressa&name={encoded_name}&format=Proposta%20Andressa",
        "pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?doctype=Proposta%20Andressa&name={encoded_name}&format=Proposta%20Andressa",
        "status": doc.status,
        "is_complete": not missing,
        "missing_requirements": missing,
    }


@frappe.whitelist(methods=["POST"])
def prepare_contract(proposal: str):
    source = frappe.get_doc("Proposta Andressa", proposal)
    _require("Proposta Andressa", "write", source)
    if source.status != "Aceita":
        frappe.throw(_("Registre o aceite da proposta antes de preparar o contrato."))
    if source.contract:
        return {"name": source.contract}
    contact = _contact(source.contact)
    contract = frappe.new_doc("Contrato Andressa")
    source_schedule = list(source.payment_schedule or [])
    if not source_schedule:
        frappe.throw(_("A proposta precisa de um cronograma de pagamento antes do contrato."))
    entry = next((row for row in source_schedule if cint(row.is_entry)), None)
    if not entry:
        frappe.throw(_("Marque a parcela de entrada na proposta antes do contrato."))
    contract.update({
        "proposal": source.name,
        "contact": contact.name,
        "status": "Rascunho",
        "client_name": contact.contact_name,
        "cpf": contact.get("cpf"),
        "whatsapp": contact.whatsapp,
        "email": contact.email,
        "address_line": contact.get("address_line"),
        "address_number": contact.get("address_number"),
        "address_complement": contact.get("address_complement"),
        "district": contact.get("district"),
        "city": contact.city,
        "state": contact.get("state"),
        "postal_code": contact.get("postal_code"),
        "contract_date": today(),
        "total_amount": source.total_amount,
        "entry_amount": entry.amount,
    })
    for index, term in enumerate(source_schedule, 1):
        contract.append("installments", {
            "installment_number": index,
            "description": term.description,
            "due_date": term.due_date,
            "amount": term.amount,
            "is_entry": cint(term.is_entry),
            "status": "Pendente",
            "reminder_date": term.reminder_date or add_days(term.due_date, -3),
        })
    contract.insert()
    source.db_set("contract", contract.name)
    source.db_set("status", "Contrato preparado")
    return {"name": contract.name}


@frappe.whitelist(methods=["POST"])
def mark_contract_generated(contract: str):
    doc = frappe.get_doc("Contrato Andressa", contract)
    _require("Contrato Andressa", "write", doc)
    missing = missing_contract_data(doc)
    if missing:
        frappe.throw(
            "Complete os dados do cliente antes de gerar o contrato: "
            + ", ".join(missing)
            + "."
        )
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


@frappe.whitelist(methods=["POST"])
def mark_signed(contract: str, signed_contract_pdf: str, signed_on: str):
    doc = frappe.get_doc("Contrato Andressa", contract)
    _require("Contrato Andressa", "write", doc)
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


@frappe.whitelist(methods=["GET", "POST"])
def contract_context(contract: str):
    doc = frappe.get_doc("Contrato Andressa", contract)
    _require("Contrato Andressa", "read", doc)
    phone = ''.join(ch for ch in (doc.whatsapp or '') if ch.isdigit())
    if phone and not phone.startswith('55'):
        phone = '55' + phone
    terms = []
    for row in doc.installments:
        completed = bool(row.reminder_completed_on)
        due = bool(row.due_date and not completed and getdate(today()) <= getdate(row.due_date) <= getdate(add_days(today(), 3)))
        message = quote(
            f"Olá, {doc.client_name}. Lembrete: {row.description.lower()} do contrato {doc.name} "
            f"vence em {formatdate(row.due_date)}. Valor: {_format_brl(row.amount)}."
        )
        terms.append({
            "name": row.name,
            "description": row.description,
            "due_date": row.due_date,
            "amount": row.amount,
            "status": row.status,
            "reminder_due": due,
            "whatsapp_url": f"https://wa.me/{phone}?text={message}" if phone else None,
        })
    entry = next((row for row in doc.installments if row.is_entry), None)
    due_term = next((row for row in terms if row["reminder_due"]), None)
    return {
        "status": doc.status,
        "missing_fields": missing_contract_data(doc),
        "signed": bool(doc.signed_on),
        "due_date": entry.due_date if entry else None,
        "reminder_due": bool(due_term),
        "reminder_installment": due_term["name"] if due_term else None,
        "whatsapp_url": due_term["whatsapp_url"] if due_term else None,
        "installments": terms,
        "pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?doctype=Contrato%20Andressa&name={quote(doc.name)}&format=Contrato%20Andressa",
    }


@frappe.whitelist(methods=["POST"])
def complete_reminder(contract: str, installment: str | None = None):
    _require("Contrato Andressa", "write", frappe.get_doc("Contrato Andressa", contract))
    if installment:
        row = frappe.get_doc("Parcela Contrato", installment)
        if row.parent != contract:
            frappe.throw(_("A parcela não pertence ao contrato informado."))
        frappe.db.set_value("Parcela Contrato", installment, "reminder_completed_on", today())
    else:
        frappe.db.set_value("Contrato Andressa", contract, "reminder_completed_on", today())
    return {"completed_on": today()}
