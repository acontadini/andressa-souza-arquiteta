"""Print context builder for the recovered Andressa Souza Arquiteta commercial proposal."""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path
import re
from urllib.parse import quote

import frappe
from frappe.utils import cint, date_diff, flt, formatdate, get_url

from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import (
    DEFAULT_COMMERCIAL_TERMS,
    missing_final_requirements,
)
from andressa_studio.domain import (
    acceptance_code,
    is_public_site_url,
    split_installments,
    whatsapp_acceptance_message,
)

OFFICE_WHATSAPP = "5527999487218"
PROPOSAL_IMAGE_DIR = ("public", "images", "proposal")


def format_brl(value):
    amount = flt(value)
    formatted = f"{amount:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {formatted}"


def format_whatsapp_display(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if digits.startswith("55") and len(digits) >= 12:
        digits = digits[2:]
    if len(digits) == 11:
        return f"({digits[:2]}) {digits[2:7]}-{digits[7:]}"
    if len(digits) == 10:
        return f"({digits[:2]}) {digits[2:6]}-{digits[6:]}"
    return str(raw or "")


@lru_cache(maxsize=16)
def _asset_data_uri(filename):
    path = Path(frappe.get_app_path("andressa_studio", *PROPOSAL_IMAGE_DIR, filename))
    if not path.exists():
        return ""
    ext = path.suffix.lower()
    mime = "image/svg+xml" if ext == ".svg" else ("image/jpeg" if ext in (".jpg", ".jpeg") else "image/png")
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def _split_lines(value):
    return [item.strip(" -\t") for item in re.split(r"[\r\n;]+", str(value or "")) if item.strip(" -\t")]


def _build_installments(doc):
    schedule = list(doc.get("payment_schedule") or [])
    if schedule:
        return [
            {
                "label": row.get("description") or ("Entrada" if cint(row.get("is_entry")) else f"Parcela {index}"),
                "detail": f"Vencimento: {formatdate(row.get('due_date'))}" if row.get("due_date") else "Vencimento a definir",
                "amount": format_brl(row.get("amount")),
                "due_date": formatdate(row.get("due_date")) if row.get("due_date") else "-",
                "is_entry": bool(cint(row.get("is_entry"))),
            }
            for index, row in enumerate(schedule, 1)
        ]
    count = max(1, cint(doc.get("installments") or 1))
    total = flt(doc.get("total_amount"))
    if total <= 0:
        return []
    return [
        {"label": "Parcela única" if count == 1 else ("Entrada" if index == 1 else f"Parcela {index}"),
         "detail": "Vencimento a definir", "amount": format_brl(amount), "due_date": "-", "is_entry": index == 1}
        for index, amount in enumerate(split_installments(total, count), 1)
    ]


def build_proposal_context(doc):
    """Build monochrome editorial context for Proposta Andressa print format."""
    contact = None
    if doc.get("contact") and frappe.db.exists("Contato Andressa", doc.get("contact")):
        contact = frappe.db.get_value(
            "Contato Andressa",
            doc.get("contact"),
            ["contact_name", "whatsapp", "email", "city", "desired_service", "notes"],
            as_dict=True,
        )

    client_name = (contact.contact_name if contact else None) or doc.get("contact") or "Cliente não identificado"
    client_city = (contact.city if contact else None) or ""
    project_location = (doc.get("project_location") or client_city or "").strip()
    project_type = (doc.get("project_type") or (contact.desired_service if contact else None) or "").strip()
    project_title = (doc.get("project_title") or project_type or "Proposta de Projeto Arquitetônico").strip()
    project_area = (doc.get("project_area") or "").strip()
    project_summary = (doc.get("project_summary") or (contact.notes if contact else None) or "").strip()
    briefing = (doc.get("briefing") or "").strip()
    client_needs = (doc.get("client_needs") or "").strip()
    priorities = _split_lines(doc.get("project_priorities"))

    selected_services = [
        {"item_name": row.get("item_name"), "description": (row.get("description") or "").strip()}
        for row in (doc.get("scope") or [])
        if cint(row.get("included"))
    ]

    proposal_date = doc.get("proposal_date")
    valid_until = doc.get("valid_until")
    validity_days = None
    if proposal_date and valid_until:
        validity_days = max(1, date_diff(valid_until, proposal_date))

    total_amount = flt(doc.get("total_amount"))
    installment_rows = _build_installments(doc)
    installments_count = len(installment_rows) or max(1, cint(doc.get("installments") or 1))

    missing = missing_final_requirements(doc)
    is_draft_incomplete = (doc.get("status") or "Rascunho") == "Rascunho" and bool(missing)

    whatsapp_number = re.sub(r"\D", "", str(frappe.conf.get("andressa_studio_whatsapp") or OFFICE_WHATSAPP))
    if whatsapp_number and not whatsapp_number.startswith("55"):
        whatsapp_number = "55" + whatsapp_number

    public_site_url = (frappe.conf.get("public_site_url") or get_url()).rstrip("/")
    token = doc.get("acceptance_token") or ""
    # O aceite online só entra no PDF com URL pública de verdade: a instalação
    # local configura localhost, que no celular do cliente não abre nada.
    acceptance_url = (
        f"{public_site_url}/aceite-proposta?token={quote(token)}"
        if token and is_public_site_url(public_site_url)
        else ""
    )
    code = acceptance_code(token)

    wa_message = (
        f"Olá, Andressa! Analisei a proposta {doc.get('name') or ''} "
        f"para {client_name} ({project_title}). Gostaria de alinhar os próximos passos."
    )
    whatsapp_url = f"https://wa.me/{whatsapp_number}?text={quote(wa_message)}" if whatsapp_number else ""
    accept_message = whatsapp_acceptance_message(
        doc.get("name") or "",
        format_brl(total_amount) if total_amount > 0 else "a definir",
        code,
    )
    whatsapp_accept_url = (
        f"https://wa.me/{whatsapp_number}?text={quote(accept_message)}" if whatsapp_number else ""
    )

    return {
        "brand_name": "Andressa Souza Arquiteta",
        "architect_name": "Andressa Souza",
        "architect_role": "Arquiteta e Urbanista",
        "office_whatsapp_display": format_whatsapp_display(whatsapp_number),
        "whatsapp_url": whatsapp_url,
        "whatsapp_accept_url": whatsapp_accept_url,
        "acceptance_code": code,
        "acceptance_url": acceptance_url,
        "proposal_number": doc.get("name") or "Rascunho",
        "status": doc.get("status") or "Rascunho",
        "is_draft_incomplete": is_draft_incomplete,
        "missing_reasons": missing,
        "client_name": client_name,
        "client_whatsapp": (contact.whatsapp if contact else "") or "",
        "client_email": (contact.email if contact else "") or "",
        "project_title": project_title,
        "project_type": project_type,
        "project_location": project_location,
        "project_area": project_area,
        "project_summary": project_summary,
        "briefing": briefing,
        "client_needs": client_needs,
        "priorities": priorities,
        "selected_services": selected_services,
        "proposal_date_formatted": formatdate(proposal_date) if proposal_date else "-",
        "valid_until_formatted": formatdate(valid_until) if valid_until else "-",
        "validity_days": validity_days,
        "estimated_days": cint(doc.get("estimated_days") or 0),
        "preliminary_deadline": (doc.get("preliminary_deadline") or "").strip(),
        "execution_deadline": (doc.get("execution_deadline") or "").strip(),
        "total_amount": total_amount,
        "amount_formatted": format_brl(total_amount) if total_amount > 0 else "A definir",
        "installments_count": installments_count,
        "installment_rows": installment_rows,
        "entry_amount": flt(doc.get("entry_amount")),
        "entry_due_date": formatdate(doc.get("entry_due_date")) if doc.get("entry_due_date") else "-",
        "payment_mode": (doc.get("payment_mode") or "Entrada + saldo em 30 dias").strip(),
        "payment_notes": (doc.get("payment_notes") or "").strip(),
        "revision_terms": (doc.get("revision_terms") or DEFAULT_COMMERCIAL_TERMS["revision_terms"]).strip(),
        "approval_terms": (doc.get("approval_terms") or DEFAULT_COMMERCIAL_TERMS["approval_terms"]).strip(),
        "not_included": (doc.get("not_included") or DEFAULT_COMMERCIAL_TERMS["not_included"]).strip(),
        "not_included_lines": _split_lines(doc.get("not_included") or DEFAULT_COMMERCIAL_TERMS["not_included"]),
        "delivery_terms": (doc.get("delivery_terms") or DEFAULT_COMMERCIAL_TERMS["delivery_terms"]).strip(),
        "logo": _asset_data_uri("logo.png"),
        "logo_light": _asset_data_uri("logo-light.png"),
        "andressa_images": [_asset_data_uri(f"andressa-{idx}.png") for idx in range(1, 4)],
        "portfolio_images": [_asset_data_uri(f"portfolio-{idx}.png") for idx in range(1, 4)],
    }
