import frappe
from frappe.utils import today

from andressa_studio.api.financial import receivables


@frappe.whitelist()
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
        "projects": frappe.get_all("Project", filters={"status": "Open"}, fields=["name", "project_name", "customer", "percent_complete"], order_by="modified desc", limit=6),
        "tasks": frappe.get_all("Task", filters={"status": ["not in", ["Completed", "Cancelled"]]}, fields=["name", "subject", "exp_end_date", "status"], order_by="exp_end_date asc", limit=6),
        "events_today": frappe.db.count("Event", {"starts_on": ["between", [today() + " 00:00:00", today() + " 23:59:59"]]}),
        "payment_reminders": reminders[:6],
    }


@frappe.whitelist()
def clients():
    return frappe.get_all("Customer", fields=["name", "customer_name", "customer_type", "territory", "modified"], order_by="modified desc", limit=200)
