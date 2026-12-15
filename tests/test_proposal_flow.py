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
    assert "def create_revision(proposal):" in commercial
    assert "is_public_site_url(public_site_url)" in commercial
    # Link público só abre proposta enviada/aceita.
    assert 'doc.status not in ("Enviada", "Aceita", "Contrato preparado")' in commercial


def test_proposal_buttons_follow_the_flow():
    source = (APP / "public/js/andressa_app.js").read_text(encoding="utf-8")
    assert "Gerar prévia do PDF" in source
    assert "Baixar PDF e marcar como enviada" in source
    assert "Baixar PDF enviado" in source
    assert "Criar revisão" in source
