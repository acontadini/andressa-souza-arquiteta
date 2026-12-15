"""Print context builder for the Contrato Andressa print format.

O texto segue o modelo de contrato que a Andressa já usava (objeto, etapas,
prazos, honorários, condições gerais, extinção e vigência), com os dados
vindos da proposta aprovada e os padrões editáveis em Integrações Andressa.
"""

from __future__ import annotations

import frappe
from frappe.utils import cint, flt, formatdate

from andressa_studio.domain import acceptance_code
from andressa_studio.proposal_print import _split_lines, format_brl

# Padrões do modelo de contrato da Andressa; editáveis em Integrações Andressa.
DEFAULTS = {
    "office_legal_name": "Andressa Garcia Souza",
    "office_document": "",
    "office_cau": "A151597-7",
    "office_address": "",
    "contract_late_fee_percent": 20,
    "included_revisions": 2,
    "extra_revision_amount": 250,
    "included_weekly_visits": 2,
    "extra_visit_amount": 250,
    "termination_percent": 75,
    "contract_validity_months": 12,
    "contract_forum": "Linhares/ES",
}

MONTHS_PT = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


def _setting(name):
    value = frappe.db.get_single_value("Integracoes Andressa", name)
    if value in (None, ""):
        return DEFAULTS[name]
    return value


def _address(doc):
    parts = []
    line = (doc.get("address_line") or "").strip()
    number = (doc.get("address_number") or "").strip()
    complement = (doc.get("address_complement") or "").strip()
    district = (doc.get("district") or "").strip()
    city = (doc.get("city") or "").strip()
    state = (doc.get("state") or "").strip()
    postal = (doc.get("postal_code") or "").strip()
    if line:
        parts.append(f"{line}, {number}" if number else line)
    if complement:
        parts.append(complement)
    if district:
        parts.append(district)
    if city:
        parts.append(f"{city}/{state}" if state else city)
    if postal:
        parts.append(f"CEP {postal}")
    return ", ".join(parts)


def _long_date(value):
    if not value:
        return ""
    date = frappe.utils.getdate(value)
    return f"{date.day} de {MONTHS_PT[date.month - 1]} de {date.year}"


def build_contract_context(doc):
    proposal = None
    if doc.get("proposal") and frappe.db.exists("Proposta Andressa", doc.get("proposal")):
        proposal = frappe.get_doc("Proposta Andressa", doc.get("proposal"))

    scope = []
    if proposal:
        scope = [
            {"item_name": row.get("item_name"), "description": (row.get("description") or "").strip()}
            for row in (proposal.get("scope") or [])
            if cint(row.get("included"))
        ]

    installments = [
        {
            "description": row.get("description") or f"Parcela {index}",
            "due_date": formatdate(row.get("due_date")) if row.get("due_date") else "a definir",
            "amount": format_brl(row.get("amount")),
        }
        for index, row in enumerate(doc.get("installments") or [], 1)
    ]

    city = (doc.get("city") or "").strip() or "Linhares"
    return {
        "contract_number": doc.get("name") or "",
        "proposal_number": doc.get("proposal") or "",
        "acceptance_code": acceptance_code(proposal.get("acceptance_token")) if proposal else "",
        "accepted_at": formatdate(proposal.get("accepted_at")) if proposal and proposal.get("accepted_at") else "",
        "client_name": (doc.get("client_name") or "").strip(),
        "client_cpf": (doc.get("cpf") or "").strip(),
        "client_address": _address(doc),
        "office_legal_name": str(_setting("office_legal_name")).strip(),
        "office_document": str(_setting("office_document") or "").strip(),
        "office_cau": str(_setting("office_cau") or "").strip(),
        "office_address": str(_setting("office_address") or "").strip(),
        "project_title": (proposal.get("project_title") or "").strip() if proposal else "",
        "project_type": (proposal.get("project_type") or "").strip() if proposal else "",
        "project_location": (proposal.get("project_location") or "").strip() if proposal else "",
        "project_summary": (proposal.get("project_summary") or "").strip() if proposal else "",
        "scope": scope,
        "preliminary_deadline": (proposal.get("preliminary_deadline") or "").strip() if proposal else "",
        "execution_deadline": (proposal.get("execution_deadline") or "").strip() if proposal else "",
        "not_included_lines": _split_lines(proposal.get("not_included")) if proposal else [],
        "delivery_terms": (proposal.get("delivery_terms") or "").strip() if proposal else "",
        "total_amount": format_brl(doc.get("total_amount")),
        "installments": installments,
        "late_fee_percent": flt(_setting("contract_late_fee_percent")),
        "included_revisions": cint(_setting("included_revisions")),
        "extra_revision_amount": format_brl(_setting("extra_revision_amount")),
        "included_weekly_visits": cint(_setting("included_weekly_visits")),
        "extra_visit_amount": format_brl(_setting("extra_visit_amount")),
        "termination_percent": flt(_setting("termination_percent")),
        "validity_months": cint(_setting("contract_validity_months")),
        "forum": str(_setting("contract_forum")).strip(),
        "signature_place_date": f"{city}, {_long_date(doc.get('contract_date'))}",
    }
