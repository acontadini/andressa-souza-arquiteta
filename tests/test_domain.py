import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("asa_domain", ROOT / "app/andressa_studio/andressa_studio/domain.py")
domain = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(domain)


def test_partial_payment():
    state = domain.payment_state("3500", "3000")
    assert state == {"expected": Decimal("3500.00"), "received": Decimal("3000.00"), "balance": Decimal("500.00"), "status": "Parcial"}


def test_full_payment_releases_project():
    assert domain.can_start_project(3500, 3500, signed=True)
    assert not domain.can_start_project(3500, 3499.99, signed=True)
    assert not domain.can_start_project(3500, 3500, signed=False)


def test_reminder_only_in_three_day_window():
    base = date(2026, 12, 5)
    assert domain.reminder_due("2026-12-08", base)
    assert not domain.reminder_due("2026-12-09", base)
    assert not domain.reminder_due("2026-12-08", base, completed=True)


def test_installment_rounding_is_exact():
    values = domain.split_installments("1000.00", 3)
    assert values == [Decimal("333.33"), Decimal("333.33"), Decimal("333.34")]
    assert sum(values) == Decimal("1000.00")
