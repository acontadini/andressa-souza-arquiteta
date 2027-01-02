import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app/andressa_studio/andressa_studio"
SPEC = importlib.util.spec_from_file_location("asa_domain", APP / "domain.py")
domain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(domain)


def test_local_urls_never_reach_the_client():
    for url in (
        "http://localhost:8091",
        "http://andressa-v1.localhost:8091",
        "http://127.0.0.1:8091",
        "http://192.168.0.10:8091",
        "http://10.0.0.5",
        "",
        None,
    ):
        assert domain.is_public_site_url(url) is False, url


def test_public_urls_are_accepted():
    for url in (
        "https://propostas.andressasouza.com.br",
        "https://abc.trycloudflare.com",
        "https://8.8.8.8",
    ):
        assert domain.is_public_site_url(url) is True, url


def test_acceptance_code_and_whatsapp_message():
    assert domain.acceptance_code("ab12-cd34ef56") == "AB12CD"
    message = domain.whatsapp_acceptance_message(
        "ASA-PROP-2026-00001", "R$ 60.000,00", "AB12CD"
    )
    assert "Aceito a proposta ASA-PROP-2026-00001" in message
    assert "R$ 60.000,00" in message
    assert "Código de conferência: AB12CD" in message


def test_pdf_cta_is_whatsapp_first():
    template = (APP / "templates/print_formats/proposta_andressa.html").read_text(
        encoding="utf-8"
    )
    assert "Aceitar pelo WhatsApp" in template
    assert "ctx.whatsapp_accept_url" in template
    assert "ctx.acceptance_code" in template
    # O aceite online só aparece com URL pública (contexto decide).
    assert "{% if ctx.acceptance_url and not ctx.is_draft_incomplete %}" in template


def test_sent_proposal_is_frozen_and_revision_exists():
    controller = (
        APP
        / "andressa_studio/doctype/proposta_andressa/proposta_andressa.py"
    ).read_text(encoding="utf-8")
    assert "PROTECTED_AFTER_SENT" in controller
    assert "Proposta enviada está congelada" in controller
    commercial = (APP / "api/commercial.py").read_text(encoding="utf-8")
    assert "def create_revision(proposal: str):" in commercial
    assert "is_public_site_url(public_site_url)" in commercial
    # Link público só abre proposta enviada/aceita.
    assert 'doc.status not in ("Enviada", "Aceita", "Contrato preparado")' in commercial


def test_proposal_buttons_follow_the_flow():
    source = (APP / "public/js/andressa_app.js").read_text(encoding="utf-8")
    assert "Gerar prévia do PDF" in source
    assert "Baixar PDF e marcar como enviada" in source
    assert "Baixar PDF enviado" in source
    assert "Criar revisão" in source


def test_prepare_contract_never_breaks_on_missing_personal_data():
    import json

    contato = json.loads(
        (APP / "andressa_studio/doctype/contato_andressa/contato_andressa.json").read_text(
            encoding="utf-8"
        )
    )
    contact_fields = {f["fieldname"] for f in contato["fields"]}
    for field in ("cpf", "address_line", "address_number", "district", "state", "postal_code"):
        assert field in contact_fields, field

    contrato = json.loads(
        (APP / "andressa_studio/doctype/contrato_andressa/contrato_andressa.json").read_text(
            encoding="utf-8"
        )
    )
    # No rascunho os dados pessoais podem faltar; a exigência é ao gerar.
    for field in contrato["fields"]:
        if field["fieldname"] in ("cpf", "address_line", "address_number", "city"):
            assert not field.get("reqd"), field["fieldname"]

    controller = (
        APP / "andressa_studio/doctype/contrato_andressa/contrato_andressa.py"
    ).read_text(encoding="utf-8")
    assert "missing_contract_data" in controller
    assert "Complete os dados do cliente antes de gerar o contrato" in controller

    commercial = (APP / "api/commercial.py").read_text(encoding="utf-8")
    assert 'contact.get("cpf")' in commercial
    assert '"missing_fields": missing_contract_data(doc)' in commercial


def test_sent_pdf_is_attached_to_the_proposal():
    commercial = (APP / "api/commercial.py").read_text(encoding="utf-8")
    assert "def _attach_sent_pdf(doc):" in commercial
    assert "def ensure_sent_pdf(proposal: str):" in commercial
    assert '"sent_pdf_url"' in commercial
    # Anexa ao enviar e garante o anexo do PDF aprovado ao registrar aceite.
    assert commercial.count("_attach_sent_pdf(doc)") >= 3
    source = (APP / "public/js/andressa_app.js").read_text(encoding="utf-8")
    assert "ensure_sent_pdf" in source
    assert "sent_pdf_url" in source


def test_contract_context_compares_dates_with_dates():
    commercial = (APP / "api/commercial.py").read_text(encoding="utf-8")
    assert "getdate(today()) <= getdate(row.due_date) <= getdate(add_days(today(), 3))" in commercial


def test_contract_template_has_full_clauses_from_the_model():
    template = (APP / "templates/print_formats/contrato_andressa.html").read_text(encoding="utf-8")
    for clause in ("Cláusula Primeira", "Cláusula Quarta", "Cláusula Oitava"):
        assert clause in template
    assert "build_contract_context" in template
    assert "Assinatura das partes" in template and "Testemunha" not in template
    assert "CD" not in template
    provision = (APP / "setup/provision.py").read_text(encoding="utf-8")
    assert "contrato_andressa.html" in provision
    hooks = (APP / "hooks.py").read_text(encoding="utf-8")
    assert "build_contract_context" in hooks


def test_contract_defaults_are_editable_settings():
    import json

    settings = json.loads(
        (APP / "andressa_studio/doctype/integracoes_andressa/integracoes_andressa.json").read_text(encoding="utf-8")
    )
    fields = {field["fieldname"]: field for field in settings["fields"]}
    for name in ("office_legal_name", "office_document", "office_cau", "contract_late_fee_percent",
                 "extra_revision_amount", "termination_percent", "contract_forum"):
        assert name in fields, name
    assert fields["contract_late_fee_percent"]["default"] == "20"
    assert fields["termination_percent"]["default"] == "75"


def test_whitelisted_apis_declare_methods_and_types():
    import re

    for filename in ("commercial.py", "financial.py", "dashboard.py"):
        source = (APP / "api" / filename).read_text(encoding="utf-8")
        for decorator in re.findall(r"@frappe\.whitelist\(([^)]*)\)", source):
            assert "methods=" in decorator, (filename, decorator)
    commercial = (APP / "api/commercial.py").read_text(encoding="utf-8")
    assert "def public_proposal(token: str)" in commercial
    assert "isinstance(token, str)" in commercial
    assert "has_permission" in commercial


def test_receivables_read_does_not_write_and_no_mid_flow_commit():
    financial = (APP / "api/financial.py").read_text(encoding="utf-8")
    assert "frappe.db.commit()" not in financial
    assert "_sync_contract(contract.name, persist=False)" in financial
    assert "fmt_money" not in financial


def test_print_templates_escape_user_text():
    for name in ("proposta_andressa.html", "contrato_andressa.html"):
        template = (APP / "templates/print_formats" / name).read_text(encoding="utf-8")
        assert template.count("| e }}") >= 30, name
        assert "| safe" not in template


def test_contract_uses_office_identity_like_the_proposal():
    template = (APP / "templates/print_formats/contrato_andressa.html").read_text(encoding="utf-8")
    for marker in ("asa-cover", "asa-parties", "asa-value-card", "ctx.logo"):
        assert marker in template, marker
    context = (APP / "contract_print.py").read_text(encoding="utf-8")
    assert "_format_cpf" in context
    assert "_format_cep" in context
