from io import BytesIO
import re
import unicodedata

import frappe
from frappe.utils import add_days
from pypdf import PdfReader

from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import (
    DEFAULT_SCOPE,
    LEGACY_DEFAULT_SCOPE,
)

IN_MEMORY_TEST_TOTAL = 12345.67
IN_MEMORY_SELECTED_SERVICES = (
    "Levantamento e briefing",
    "Projeto arquitetônico",
    "Imagens em 3D de fachada externa",
    "Pontos elétricos",
    "Projeto executivo de marcenaria",
)


def _extract_pdf_text(pdf_bytes):
    if not pdf_bytes.startswith(b"%PDF-"):
        frappe.throw("O mecanismo de impressão não retornou um PDF válido.")
    reader = PdfReader(BytesIO(pdf_bytes))
    return reader, "\n".join(page.extract_text() or "" for page in reader.pages)


def verify_proposal_pdf_render(save_sample_path=None):
    """Render populated final and incomplete draft proposal copies without writing test values to DB."""
    names = frappe.get_all(
        "Proposta Andressa",
        filters={"status": "Rascunho"},
        pluck="name",
        order_by="creation desc",
        limit_page_length=1,
    )
    if not names:
        frappe.throw("É necessário um rascunho existente para verificar o PDF.")

    source = frappe.get_doc("Proposta Andressa", names[0])
    original_total = source.total_amount
    original_scope = [(row.item_name, row.included, row.description) for row in source.scope]
    client_name = frappe.db.get_value("Contato Andressa", source.contact, "contact_name")

    # 1) Incomplete draft PDF must explicitly state it is an incomplete preview.
    incomplete = frappe.get_doc(source.as_dict())
    incomplete.total_amount = 0
    incomplete.set("scope", [])
    for item in DEFAULT_SCOPE:
        incomplete.append("scope", {"item_name": item, "included": 0})
    draft_pdf = frappe.get_print(
        incomplete.doctype,
        incomplete.name,
        "Proposta Andressa",
        as_pdf=True,
        doc=incomplete,
        pdf_generator="wkhtmltopdf",
    )
    draft_reader, draft_text = _extract_pdf_text(draft_pdf)
    normalized_draft = " ".join(unicodedata.normalize("NFKC", draft_text).split()).upper()
    if "DOCUMENTO INCOMPLETO" not in normalized_draft or "RASCUNHO" not in normalized_draft:
        frappe.throw("O PDF de rascunho incompleto deve exibir aviso explícito de prévia.")

    # 2) Complete final proposal PDF (in-memory only).
    sample = frappe.get_doc(source.as_dict())
    sample.project_title = "Residência Contemporânea — Projeto Completo"
    sample.project_type = "Arquitetura + Interiores"
    sample.project_location = "Linhares - ES"
    sample.project_area = "240 m²"
    sample.project_summary = "Projeto arquitetônico completo com foco em conforto, iluminação natural e integração dos espaços."
    sample.briefing = "Família busca ambientes integrados, iluminados e fáceis de manter."
    sample.client_needs = "Conforto térmico, circulação fluida e marcenaria funcional."
    sample.project_priorities = "Integração sala e cozinha\nConforto térmico e luminotécnico\nMarcenaria funcional"
    sample.total_amount = IN_MEMORY_TEST_TOTAL
    sample.payment_mode = "Parcelamento personalizado"
    sample.entry_amount = 4115.22
    sample.entry_due_date = sample.proposal_date
    sample.installments = 3
    sample.set("payment_schedule", [])
    for index, amount in enumerate((4115.22, 4115.22, 4115.23), 1):
        due_date = add_days(sample.proposal_date, (index - 1) * 30)
        sample.append("payment_schedule", {
            "installment_number": index,
            "description": "Entrada" if index == 1 else f"Parcela {index}",
            "due_date": due_date,
            "amount": amount,
            "is_entry": 1 if index == 1 else 0,
            "reminder_date": add_days(due_date, -3),
        })
    sample.estimated_days = 45
    sample.preliminary_deadline = "até 10 dias úteis"
    sample.execution_deadline = "30 dias úteis após aprovação"
    sample.set("scope", [])
    for item in DEFAULT_SCOPE:
        sample.append(
            "scope",
            {"item_name": item, "included": int(item in IN_MEMORY_SELECTED_SERVICES)},
        )

    pdf = frappe.get_print(
        sample.doctype,
        sample.name,
        "Proposta Andressa",
        as_pdf=True,
        doc=sample,
        pdf_generator="wkhtmltopdf",
    )
    reader, rendered_text = _extract_pdf_text(pdf)
    normalized_rendered = " ".join(unicodedata.normalize("NFKC", rendered_text).split())
    normalized_upper = normalized_rendered.upper()
    if len(reader.pages) != 9:
        frappe.throw(f"Esperadas 9 páginas no modelo recuperado, mas foram geradas {len(reader.pages)}.")
    if "DOCUMENTO INCOMPLETO" in normalized_upper:
        frappe.throw("A proposta completa não deve exibir alerta de rascunho incompleto.")
    if "ANDRESSA STUDIO" in normalized_upper:
        frappe.throw("A marca antiga 'Andressa Studio' não pode aparecer no PDF comercial.")
    if client_name not in normalized_rendered or sample.name not in normalized_rendered:
        frappe.throw("O PDF não identifica o cliente e a proposta.")
    for expected_snippet in (
        "Andressa Souza Arquiteta",
        "FAACZ",
        "13 anos de experiência",
        "Residência Contemporânea",
        "Linhares - ES",
        "240 m2",
        "Integração sala e cozinha",
        "Família busca ambientes integrados",
        "Conforto térmico, circulação fluida",
        "45 dias",
        "WhatsApp",
    ):
        if expected_snippet not in normalized_rendered:
            frappe.throw(f"Conteúdo esperado ausente no PDF: {expected_snippet}")
    scope_page_text = " ".join(unicodedata.normalize("NFKC", reader.pages[3].extract_text() or "").split())
    for item in IN_MEMORY_SELECTED_SERVICES:
        if item not in scope_page_text:
            frappe.throw(f"Serviço selecionado ausente na página de escopo do PDF: {item}")
    for item in DEFAULT_SCOPE:
        if item not in IN_MEMORY_SELECTED_SERVICES and item in scope_page_text:
            frappe.throw(f"Serviço não selecionado apareceu na página de escopo do PDF: {item}")
    for forbidden_legacy in (
        "Planta arquitetônica",
        "Marcenaria planejada",
        "Pontos elétricos e hidráulicos",
    ):
        if forbidden_legacy in normalized_rendered:
            frappe.throw(f"Serviço legado proibido apareceu no PDF: {forbidden_legacy}")

    digits = "".join(char for char in rendered_text if char.isdigit())
    normalized_text = normalized_rendered.casefold()
    if "1234567" not in digits or not re.search(r"\b3\s*parcela", normalized_text):
        frappe.throw("O PDF não contém o valor total e o parcelamento.")
    if "411522" not in digits or "411523" not in digits:
        frappe.throw("O PDF não contém os valores exatos das parcelas.")

    if save_sample_path:
        with open(save_sample_path, "wb") as handle:
            handle.write(pdf)

    current = frappe.get_doc("Proposta Andressa", source.name)
    if current.total_amount != original_total:
        frappe.throw("O teste alterou o valor persistido da proposta.")
    if [(row.item_name, row.included, row.description) for row in current.scope] != original_scope:
        frappe.throw("O teste alterou o escopo persistido da proposta.")

    return {
        "status": "ok",
        "pdf_bytes": len(pdf),
        "pages": len(reader.pages),
        "draft_pages": len(draft_reader.pages),
        "database_unchanged": True,
    }
