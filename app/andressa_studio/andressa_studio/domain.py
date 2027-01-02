from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import ipaddress
import re
from urllib.parse import urlparse

MONEY = Decimal("0.01")
DEFAULT_REMINDER_DAYS = 3
DEFAULT_SECOND_INSTALLMENT_DAYS = 30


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


def reminder_due(due_date, today_date=None, completed=False, reminder_days=DEFAULT_REMINDER_DAYS):
    if not due_date or completed:
        return False
    if isinstance(due_date, str):
        due_date = date.fromisoformat(due_date)
    today_date = today_date or date.today()
    return today_date <= due_date <= today_date + timedelta(days=int(reminder_days))


def split_installments(total, count):
    total, count = money(total), int(count)
    if count < 1:
        raise ValueError("count must be at least 1")
    base = (total / count).quantize(MONEY, rounding=ROUND_HALF_UP)
    values = [base] * count
    values[-1] += total - sum(values)
    return values


def _as_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def default_payment_schedule(total, entry_amount=None, entry_due_date=None, reminder_days=DEFAULT_REMINDER_DAYS):
    """Build the standard entry + balance in 30 days plan without side effects."""
    total = money(total)
    if total <= 0:
        return []
    due = _as_date(entry_due_date or date.today())
    entry = money(entry_amount) if money(entry_amount) > 0 else (total / 2).quantize(MONEY, rounding=ROUND_HALF_UP)
    if entry <= 0 or entry >= total:
        raise ValueError("entry must be greater than zero and lower than total")
    balance = total - entry
    second_due = due + timedelta(days=DEFAULT_SECOND_INSTALLMENT_DAYS)
    reminder_days = max(0, int(reminder_days))
    return [
        {
            "installment_number": 1,
            "description": "Entrada",
            "due_date": due.isoformat(),
            "amount": entry,
            "is_entry": 1,
            "reminder_date": (due - timedelta(days=reminder_days)).isoformat(),
        },
        {
            "installment_number": 2,
            "description": "Saldo em 30 dias",
            "due_date": second_due.isoformat(),
            "amount": balance,
            "is_entry": 0,
            "reminder_date": (second_due - timedelta(days=reminder_days)).isoformat(),
        },
    ]


def payment_schedule_total(rows):
    return sum((money(row.get("amount")) for row in rows), Decimal("0.00"))


def validate_payment_schedule(total, rows):
    """Return human-readable errors for a persisted proposal schedule."""
    rows = list(rows or [])
    errors = []
    if not rows:
        return ["Informe ao menos uma parcela."]
    if any(money(row.get("amount")) <= 0 for row in rows):
        errors.append("Todas as parcelas devem ter valor maior que zero.")
    if any(not row.get("due_date") for row in rows):
        errors.append("Todas as parcelas devem ter vencimento.")
    entries = [row for row in rows if int(row.get("is_entry") or 0)]
    if len(entries) != 1:
        errors.append("Marque exatamente uma parcela como entrada.")
    if abs(payment_schedule_total(rows) - money(total)) > MONEY:
        errors.append("A soma das parcelas deve corresponder ao valor total.")
    return errors


def is_public_site_url(url):
    """True only for a URL a client can open from their own phone.

    The local install configures public_site_url as http://localhost:8091,
    which points at the client's own device and must never reach a PDF.
    """
    try:
        parsed = urlparse(str(url or "").strip())
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return "." in host
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_unspecified
    )


def acceptance_code(token):
    """Short human-checkable code derived from the proposal token."""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", str(token or ""))
    return cleaned[:6].upper()


def whatsapp_acceptance_message(proposal_name, total_formatted, code):
    return (
        f"Olá, Andressa! Aceito a proposta {proposal_name}, "
        f"no valor de {total_formatted}, conforme o PDF recebido. "
        f"Código de conferência: {code}."
    )
