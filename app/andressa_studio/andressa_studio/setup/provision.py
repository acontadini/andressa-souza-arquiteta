from pathlib import Path

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLE = "Andressa Operacional"


def _ensure_role():
    if not frappe.db.exists("Role", ROLE):
        frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)


def _grant_standard_permissions():
    from frappe.permissions import add_permission, update_permission_property
    matrix = {
        "Customer": ("read",),
        "Project": ("read", "create", "write"),
        "Task": ("read", "create", "write"),
        "Event": ("read", "create", "write"),
        "File": ("read", "create", "write"),
        "Sales Invoice": ("read",),
        "Payment Entry": ("read",),
    }
    for doctype, rights in matrix.items():
        if not frappe.db.exists("DocPerm", {"parent": doctype, "role": ROLE, "permlevel": 0}):
            add_permission(doctype, ROLE, 0)
        for right in rights:
            update_permission_property(doctype, ROLE, 0, right, 1)


def _ensure_company():
    company = frappe.db.get_single_value("Global Defaults", "default_company")
    if company and frappe.db.exists("Company", company):
        return company
    company = frappe.db.get_value("Company", {}, "name")
    if not company:
        doc = frappe.get_doc({
            "doctype": "Company",
            "company_name": "Andressa Souza Arquiteta",
            "abbr": "ASA",
            "default_currency": "BRL",
            "country": "Brazil",
            "create_chart_of_accounts_based_on": "Standard Template",
            "chart_of_accounts": "Standard",
        })
        try:
            doc.insert(ignore_permissions=True)
            company = doc.name
        except Exception:
            frappe.log_error(frappe.get_traceback(), "Provisionamento da empresa")
            company = frappe.db.get_value("Company", {}, "name")
    if company:
        frappe.db.set_single_value("Global Defaults", "default_company", company)
        frappe.db.set_default("company", company)
    return company


def _ensure_item():
    if frappe.db.exists("Item", "ASA-SERVICO"):
        return
    item_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "Services"
    stock_uom = frappe.db.get_value("UOM", {"enabled": 1}, "name") or "Unit"
    if not frappe.db.exists("Item Group", item_group):
        if not frappe.db.exists("Item Group", "All Item Groups"):
            frappe.get_doc({
                "doctype": "Item Group",
                "item_group_name": "All Item Groups",
                "is_group": 1,
                "parent_item_group": "",
            }).insert(ignore_permissions=True)
        frappe.get_doc({
            "doctype": "Item Group",
            "item_group_name": item_group,
            "is_group": 0,
            "parent_item_group": "All Item Groups",
        }).insert(ignore_permissions=True)
    if not frappe.db.exists("UOM", stock_uom):
        frappe.get_doc({
            "doctype": "UOM",
            "uom_name": stock_uom,
            "must_be_whole_number": 0,
            "enabled": 1,
        }).insert(ignore_permissions=True)
    elif not frappe.db.get_value("UOM", stock_uom, "enabled"):
        frappe.db.set_value("UOM", stock_uom, "enabled", 1)
    frappe.get_doc({
        "doctype": "Item",
        "item_code": "ASA-SERVICO",
        "item_name": "Serviços de Arquitetura",
        "item_group": item_group,
        "stock_uom": stock_uom,
        "is_stock_item": 0,
        "is_sales_item": 1,
        "include_item_in_manufacturing": 0,
    }).insert(ignore_permissions=True)


def _ensure_payment_modes():
    for name, mode_type in (("PIX", "Bank"), ("Transferência", "Bank"), ("Dinheiro", "Cash")):
        if not frappe.db.exists("Mode of Payment", name):
            frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": name, "type": mode_type, "enabled": 1}).insert(ignore_permissions=True)


def _print_template(kind):
    if kind == "proposal":
        template_path = Path(frappe.get_app_path("andressa_studio", "templates", "print_formats", "proposta_andressa.html"))
        return template_path.read_text(encoding="utf-8")
    logo = """<div class='asa-print-brand'><img src='{{ frappe.utils.get_url("/assets/andressa_studio/images/andressa-logo.svg") }}' alt='Andressa Souza Arquiteta'></div>"""
    style = """<style>
    .print-format{font-family:Arial,sans-serif;color:#171717;line-height:1.5}.asa-print-brand{border-bottom:2px solid #111;padding-bottom:16px;margin-bottom:24px}.asa-print-brand img{display:block;width:280px;height:auto}.asa-title{font-family:Georgia,serif;font-size:28px;margin:4px 0 10px}.asa-kicker{font-size:10px;letter-spacing:.16em;color:#666}.asa-meta{color:#555;margin:4px 0}.asa-section{margin:22px 0}.asa-section h2{font:18px Georgia,serif;margin:0 0 8px;border-bottom:1px solid #bbb;padding-bottom:6px}.asa-table{width:100%;border-collapse:collapse}.asa-table th,.asa-table td{padding:8px;border-bottom:1px solid #ddd;text-align:left}.asa-value{background:#f2f2f2;padding:14px;margin:16px 0}.asa-value strong{font-size:18px}@media print{.print-format{padding:0}.asa-section,.asa-value{break-inside:avoid}}</style>"""
    body = """<h1 class='asa-title'>Contrato {{ doc.name }}</h1><p>Contratante: <b>{{ doc.client_name }}</b> · CPF {{ doc.cpf }}</p><p>Endereço: {{ doc.address_line }}, {{ doc.address_number }}{% if doc.address_complement %}, {{ doc.address_complement }}{% endif %} · {{ doc.city }}/{{ doc.state }}</p><div class='asa-box'><b>Objeto</b><br>Prestação de serviços de arquitetura conforme escopo da proposta {{ doc.proposal }}.</div><h3>Valores e vencimentos</h3><table class='asa-table'><tr><th>Parcela</th><th>Vencimento</th><th>Valor</th></tr>{% for row in doc.installments %}<tr><td>{{ row.description }}</td><td>{{ frappe.utils.formatdate(row.due_date) }}</td><td>{{ frappe.utils.fmt_money(row.amount) }}</td></tr>{% endfor %}</table><p>Valor total: <b>{{ frappe.utils.fmt_money(doc.total_amount) }}</b>.</p><p>O projeto será liberado após a quitação integral da entrada.</p><div class='asa-sign'>{{ doc.client_name }}<br>Contratante</div>"""
    return style + logo + body


def _ensure_print_formats():
    for name, doctype, kind in (("Proposta Andressa", "Proposta Andressa", "proposal"), ("Contrato Andressa", "Contrato Andressa", "contract")):
        values = {"doc_type": doctype, "print_format_type": "Jinja", "custom_format": 1, "html": _print_template(kind), "disabled": 0}
        if frappe.db.exists("Print Format", name):
            frappe.db.set_value("Print Format", name, values)
        else:
            frappe.get_doc({"doctype": "Print Format", "name": name, **values}).insert(ignore_permissions=True)


def _ensure_system_settings():
    frappe.db.set_single_value("System Settings", "language", "pt-BR")
    frappe.db.set_single_value("System Settings", "time_zone", "America/Sao_Paulo")
    frappe.db.set_single_value("System Settings", "country", "Brazil")
    frappe.db.set_single_value("System Settings", "date_format", "dd/mm/yyyy")
    frappe.db.set_single_value("Global Defaults", "default_currency", "BRL")


def _mark_setup_complete():
    for app in ("frappe", "erpnext"):
        frappe.db.set_value(
            "Installed Application",
            {"app_name": app},
            "is_setup_complete",
            1,
        )


def _migrate_unselected_draft_scopes():
    from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import (
        DEFAULT_SCOPE,
        LEGACY_DEFAULT_SCOPE,
    )

    drafts = frappe.get_all(
        "Proposta Andressa",
        filters={"status": "Rascunho"},
        pluck="name",
    )
    for name in drafts:
        proposal = frappe.get_doc("Proposta Andressa", name)
        current_scope = tuple(row.item_name for row in proposal.scope)
        if proposal.contract or any(row.included for row in proposal.scope):
            continue
        if current_scope != LEGACY_DEFAULT_SCOPE:
            continue
        proposal.set("scope", [])
        for item in DEFAULT_SCOPE:
            proposal.append("scope", {"included": 0, "item_name": item})
        proposal.save(ignore_permissions=True)


def _migrate_draft_payment_schedules():
    """Populate only empty draft schedules; never overwrite negotiated or accepted terms."""
    from andressa_studio.andressa_studio.doctype.proposta_andressa.proposta_andressa import (
        DEFAULT_PAYMENT_MODE,
    )
    from andressa_studio.domain import DEFAULT_REMINDER_DAYS, default_payment_schedule

    drafts = frappe.get_all(
        "Proposta Andressa",
        filters={"status": "Rascunho"},
        pluck="name",
    )
    for name in drafts:
        proposal = frappe.get_doc("Proposta Andressa", name)
        if proposal.contract or proposal.payment_schedule or not proposal.total_amount:
            continue
        proposal.payment_mode = proposal.payment_mode or DEFAULT_PAYMENT_MODE
        proposal.entry_due_date = proposal.entry_due_date or proposal.proposal_date or frappe.utils.today()
        proposal.reminder_days_before = DEFAULT_REMINDER_DAYS
        try:
            rows = default_payment_schedule(
                proposal.total_amount,
                proposal.entry_amount,
                proposal.entry_due_date,
                DEFAULT_REMINDER_DAYS,
            )
        except ValueError:
            continue
        proposal.set("payment_schedule", [])
        for row in rows:
            proposal.append("payment_schedule", {**row, "amount": float(row["amount"])})
        proposal.entry_amount = float(rows[0]["amount"])
        proposal.installments = len(rows)
        proposal.save(ignore_permissions=True)


def after_install():
    _ensure_role()
    _ensure_system_settings()
    _ensure_company()
    _ensure_item()
    _ensure_payment_modes()
    _ensure_print_formats()
    _grant_standard_permissions()
    _mark_setup_complete()
    frappe.db.commit()


def after_migrate():
    _ensure_role()
    _ensure_item()
    _migrate_unselected_draft_scopes()
    _migrate_draft_payment_schedules()
    _ensure_print_formats()
    _grant_standard_permissions()
    _mark_setup_complete()
    frappe.db.commit()


def create_operational_user(email="andressa@local.test", password=None):
    _ensure_role()
    if not frappe.db.exists("User", email):
        user = frappe.get_doc({
            "doctype": "User",
            "email": email,
            "first_name": "Andressa",
            "last_name": "Souza",
            "enabled": 1,
            "send_welcome_email": 0,
            "user_type": "System User",
            "roles": [{"role": ROLE}],
        })
        user.insert(ignore_permissions=True)
    else:
        user = frappe.get_doc("User", email)
        if ROLE not in [row.role for row in user.roles]:
            user.append("roles", {"role": ROLE})
            user.save(ignore_permissions=True)
    if password:
        from frappe.utils.password import update_password
        update_password(email, password)
    frappe.db.set_value("User", email, "default_workspace", "Home")
    frappe.db.set_value("User", email, "desk_theme", "Light")
    frappe.db.commit()
    return {"email": email, "role": ROLE}
