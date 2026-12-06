from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

MONEY = Decimal("0.01")


def money(value):
    return Decimal(str(value or 0)).quantize(MONEY, rounding=ROUND_HALF_UP)


def payment_state(expected, received):
    expected, received = money(expected), money(received)
    balance = max(expected - received, Decimal("0.00"))
    if received <= 0:
        status = "Pendente"
    elif balance > 0:
        status = "Parcial"
    else:
        status = "Quitada"
    return {"expected": expected, "received": received, "balance": balance, "status": status}


def can_start_project(expected, received, signed):
    return bool(signed) and payment_state(expected, received)["balance"] == 0


def reminder_due(due_date, today_date=None, completed=False):
    if not due_date or completed:
        return False
    if isinstance(due_date, str):
        due_date = date.fromisoformat(due_date)
    today_date = today_date or date.today()
    return today_date <= due_date <= today_date + timedelta(days=3)


def split_installments(total, count):
    total, count = money(total), int(count)
    if count < 1:
        raise ValueError("count must be at least 1")
    base = (total / count).quantize(MONEY, rounding=ROUND_HALF_UP)
    values = [base] * count
    values[-1] += total - sum(values)
    return values
