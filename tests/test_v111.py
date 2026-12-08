import sys

sys.dont_write_bytecode = True

import importlib.util
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app/andressa_studio/andressa_studio"
SPEC = importlib.util.spec_from_file_location("asa_domain_v111", APP / "domain.py")
domain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(domain)


def test_standard_plan_is_entry_and_balance_exactly_30_days_later():
    rows = domain.default_payment_schedule("6000", "2250", "2026-12-10")
    assert rows[0]["amount"] == Decimal("2250.00")
    assert rows[0]["due_date"] == "2026-12-10"
    assert rows[1]["amount"] == Decimal("3750.00")
    assert rows[1]["due_date"] == "2027-01-09"
    assert rows[1]["reminder_date"] == "2027-01-06"
    assert sum(row["amount"] for row in rows) == Decimal("6000.00")


def test_custom_schedule_validation_requires_exact_total_and_one_entry():
    valid = [
        {"amount": "2000", "due_date": "2026-12-10", "is_entry": 1},
        {"amount": "1500", "due_date": "2027-01-10", "is_entry": 0},
        {"amount": "2500", "due_date": "2027-02-10", "is_entry": 0},
    ]
    assert domain.validate_payment_schedule("6000", valid) == []
    assert domain.validate_payment_schedule("6100", valid) == ["A soma das parcelas deve corresponder ao valor total."]
    assert "Marque exatamente uma parcela como entrada." in domain.validate_payment_schedule("6000", [{**row, "is_entry": 0} for row in valid])


def test_reminder_is_due_only_in_three_day_window():
    assert domain.reminder_due("2027-01-09", date(2027, 1, 6))
    assert not domain.reminder_due("2027-01-09", date(2027, 1, 5))
    assert not domain.reminder_due("2027-01-09", date(2027, 1, 6), completed=True)


def test_proposal_doctype_contains_all_required_project_and_payment_fields():
    path = APP / "andressa_studio/doctype/proposta_andressa/proposta_andressa.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    fields = {row["fieldname"]: row for row in doc["fields"]}
    required = {
        "project_type", "project_location", "project_area", "project_summary", "briefing",
        "client_needs", "project_priorities", "total_amount", "payment_mode", "entry_amount",
        "entry_due_date", "reminder_days_before", "payment_schedule", "payment_notes",
        "preliminary_deadline", "execution_deadline", "revision_terms", "approval_terms",
        "not_included", "delivery_terms",
    }
    assert required <= set(fields)
    assert fields["payment_schedule"]["options"] == "Parcela Proposta"
    assert fields["reminder_days_before"]["default"] == "3"


def test_child_schedule_persists_due_amount_entry_and_reminder():
    path = APP / "andressa_studio/doctype/parcela_proposta/parcela_proposta.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["istable"] == 1
    assert {row["fieldname"] for row in doc["fields"]} == {
        "installment_number", "description", "due_date", "amount", "is_entry", "reminder_date"
    }


def test_contract_copies_the_approved_schedule_instead_of_recalculating_it():
    source = (APP / "api/commercial.py").read_text(encoding="utf-8")
    assert "source_schedule = list(source.payment_schedule or [])" in source
    assert '"due_date": term.due_date' in source
    assert '"amount": term.amount' in source
    assert '"reminder_date": term.reminder_date or add_days(term.due_date, -3)' in source
    assert "7 + (index - 1) * 30" not in source


def test_public_acceptance_contains_briefing_scope_investment_and_schedule():
    source = (APP / "www/aceite-proposta.html").read_text(encoding="utf-8")
    for expected in ("BRIEFING", "NECESSIDADES E EXPECTATIVAS", "Cronograma de pagamento", "Escopo incluído", "INVESTIMENTO"):
        assert expected in source
    assert "payment_schedule" in source


def test_professional_template_has_exactly_nine_fixed_pages_and_new_data():
    template = (APP / "templates/print_formats/proposta_andressa.html").read_text(encoding="utf-8")
    assert template.count('<section class="asa-page') == 9
    for number in range(2, 9):
        assert f">0{number}</span>" in template
    assert "ctx.briefing" in template
    assert "ctx.client_needs" in template
    assert "term.detail" in template
    assert ".asa-dark-card h3 { color: #ffffff; }" in template


def test_reminders_are_visible_on_home_and_receivables_but_never_auto_sent():
    dashboard = (APP / "api/dashboard.py").read_text(encoding="utf-8")
    home = (APP / "andressa_studio/page/andressa_inicio/andressa_inicio.js").read_text(encoding="utf-8")
    receivables = (APP / "andressa_studio/page/andressa_recebimentos/andressa_recebimentos.js").read_text(encoding="utf-8")
    assert "payment_reminders" in dashboard and "payment_reminders" in home
    assert "Lembrar pelo WhatsApp" in receivables
    assert "Nenhuma mensagem é enviada automaticamente" in receivables


def test_migration_only_populates_empty_drafts_and_preserves_negotiated_terms():
    provision = (APP / "setup/provision.py").read_text(encoding="utf-8")
    migration = provision.split("def _migrate_draft_payment_schedules():", 1)[1].split("\ndef after_install", 1)[0]
    assert 'filters={"status": "Rascunho"}' in migration
    assert "proposal.contract or proposal.payment_schedule or not proposal.total_amount" in migration
    assert "proposal.set(\"payment_schedule\", [])" in migration


def _run_without_pytest():
    """Execute the focused checks with only the Python standard library."""
    tests = sorted(
        (name, value)
        for name, value in globals().items()
        if name.startswith("test_") and callable(value)
    )
    failures = []
    for name, test in tests:
        try:
            test()
            print(f"[OK] {name}")
        except Exception as exc:  # noqa: BLE001 - this is a small standalone runner
            failures.append((name, exc))
            print(f"[FALHA] {name}: {exc}")
    print(f"RESULTADO: {len(tests) - len(failures)}/{len(tests)} testes focados aprovados.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    _run_without_pytest()
