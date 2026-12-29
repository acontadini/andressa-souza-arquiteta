import frappe
from frappe.utils import add_days, getdate, today

from andressa_studio.api.financial import receivables


def _due_date(row):
    due = row.get("due_date")
    return getdate(due) if due else None


def _days_since(value):
    if not value:
        return None
    return (getdate(today()) - getdate(value)).days


@frappe.whitelist(methods=["GET", "POST"])
def daily_panel():
    rows = receivables()
    today_date = getdate(today())
    in_seven_days = add_days(today_date, 7)

    receivables_today = [row for row in rows if _due_date(row) == today_date]
    receivables_next_7_days = [
        row for row in rows
        if _due_date(row) and today_date < _due_date(row) <= in_seven_days
    ]
    month_rows = [
        row for row in rows
        if _due_date(row) and _due_date(row).year == today_date.year and _due_date(row).month == today_date.month
    ]

    # Propostas aguardando aceite: status real usado pelo fluxo comercial é "Enviada".
    # Não há campo de data de envio no DocType, então os dias desde o envio usam
    # a última modificação como aproximação (o envio salva o documento).
    pending_proposals = []
    for proposal in frappe.get_list(
        "Proposta Andressa",
        filters={"status": "Enviada"},
        fields=["name", "contact", "total_amount", "modified", "proposal_date"],
        order_by="modified asc",
    ):
        pending_proposals.append({
            "name": proposal.name,
            "client_name": frappe.db.get_value("Contato Andressa", proposal.contact, "contact_name") or "",
            "total_amount": float(proposal.total_amount or 0),
            "days_since_sent": _days_since(proposal.modified),
            "proposal_date": proposal.proposal_date,
        })

    # Projetos ativos: mesmo critério da home (Project nativo com status "Open").
    active_projects = frappe.get_all(
        "Project",
        filters={"status": "Open"},
        fields=["name", "project_name", "customer", "percent_complete"],
        order_by="modified desc",
        limit_page_length=6,
    )

    # Contatos pendentes: o DocType Contato Andressa não tem campo de data de
    # último contato — só creation/modified padrão. Por isso "sem retorno" aqui
    # significa status Novo ou Em conversa, ordenado pelo menos recente, e os
    # dias exibidos são desde a última modificação (aproximação, não a data
    # real do último contato).
    stale_contacts = []
    for contact in frappe.get_list(
        "Contato Andressa",
        filters={"status": ["in", ["Novo", "Em conversa"]]},
        fields=["name", "contact_name", "status", "whatsapp", "modified"],
        order_by="modified asc",
        limit_page_length=20,
    ):
        stale_contacts.append({
            "name": contact.name,
            "contact_name": contact.contact_name,
            "status": contact.status,
            "whatsapp": contact.whatsapp,
            "days_since_update": _days_since(contact.modified),
        })

    return {
        "date": today(),
        "receivables_today": receivables_today,
        "receivables_next_7_days": receivables_next_7_days,
        "month_summary": {
            "expected": sum(float(row.get("expected") or 0) for row in month_rows),
            "received": sum(float(row.get("received") or 0) for row in month_rows),
        },
        "pending_proposals": pending_proposals,
        "active_projects": active_projects,
        "stale_contacts": stale_contacts,
    }


@frappe.whitelist(methods=["GET", "POST"])
def home():
    user = frappe.session.user
    payment_rows = receivables()
    reminders = [row for row in payment_rows if row.get("reminder_due")]
    return {
        "date": today(),
        "first_name": frappe.db.get_value("User", user, "first_name") or "Andressa",
        "counts": {
            "contacts": frappe.db.count("Contato Andressa", {"status": ["not in", ["Convertido em cliente", "Arquivado"]]}),
            "proposals": frappe.db.count("Proposta Andressa", {"status": ["in", ["Rascunho", "Enviada", "Aceita"]]}),
            "contracts": frappe.db.count("Contrato Andressa", {"status": ["not in", ["Projeto iniciado"]]}),
            "receivables": sum(1 for row in payment_rows if row.get("balance", 0) > 0),
            "reminders": len(reminders),
            "payables": frappe.db.count("Conta a Pagar Andressa", {"status": "Pendente"}),
            "content": frappe.db.count("Banco de Conteudo", {"status": "Disponível"}),
        },
        "projects": frappe.get_all("Project", filters={"status": "Open"}, fields=["name", "project_name", "customer", "percent_complete"], order_by="modified desc", limit_page_length=6),
        "tasks": frappe.get_all("Task", filters={"status": ["not in", ["Completed", "Cancelled"]]}, fields=["name", "subject", "exp_end_date", "status"], order_by="exp_end_date asc", limit_page_length=6),
        "events_today": frappe.db.count("Event", {"starts_on": ["between", [today() + " 00:00:00", today() + " 23:59:59"]]}),
        "payment_reminders": reminders[:6],
    }


@frappe.whitelist(methods=["GET", "POST"])
def clients():
    return frappe.get_all("Customer", fields=["name", "customer_name", "customer_type", "territory", "modified"], order_by="modified desc", limit_page_length=200)
