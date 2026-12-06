from io import BytesIO
import re

import frappe
from pypdf import PdfReader

from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import DEFAULT_SCOPE

IN_MEMORY_TEST_TOTAL = 12345.67
IN_MEMORY_SELECTED_SERVICES = ("Projeto arquitetônico", "Pontos elétricos")


def verify_proposal_pdf_render():
    """Render a populated proposal copy without writing test values to the database."""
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
    sample = frappe.get_doc(source.as_dict())
    sample.total_amount = IN_MEMORY_TEST_TOTAL
    sample.installments = 3
    sample.estimated_days = 45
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
    if not pdf.startswith(b"%PDF-"):
        frappe.throw("O mecanismo de impressão não retornou um PDF válido.")

    reader = PdfReader(BytesIO(pdf))
    rendered_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    client_name = frappe.db.get_value("Contato Andressa", source.contact, "contact_name")
    if client_name not in rendered_text or sample.name not in rendered_text:
        frappe.throw("O PDF não identifica o cliente e a proposta.")
    for item in IN_MEMORY_SELECTED_SERVICES:
        if item not in rendered_text:
            frappe.throw(f"Serviço selecionado ausente no PDF: {item}")
    for item in DEFAULT_SCOPE:
        if item not in IN_MEMORY_SELECTED_SERVICES and item in rendered_text:
            frappe.throw(f"Serviço não selecionado apareceu no PDF: {item}")
    digits = "".join(char for char in rendered_text if char.isdigit())
    normalized_text = " ".join(rendered_text.split()).casefold()
    if "1234567" not in digits or not re.search(r"\b3\s*parcela", normalized_text):
        frappe.throw("O PDF não contém o valor e a condição de pagamento.")

    current = frappe.get_doc("Proposta Andressa", source.name)
    if current.total_amount != original_total:
        frappe.throw("O teste alterou o valor persistido da proposta.")
    if [(row.item_name, row.included, row.description) for row in current.scope] != original_scope:
        frappe.throw("O teste alterou o escopo persistido da proposta.")

    return {"status": "ok", "pdf_bytes": len(pdf), "pages": len(reader.pages), "database_unchanged": True}
