from pathlib import Path

import frappe


def run():
    required_doctypes = [
        "Contato Andressa", "Proposta Andressa", "Contrato Andressa",
        "Conta a Pagar Andressa", "Banco de Conteudo", "Publicacao Andressa", "Parcela Proposta",
    ]
    required_pages = ["andressa-inicio", "andressa-recebimentos", "andressa-clientes", "andressa-painel-dia"]
    failures = []
    for name in required_doctypes:
        if not frappe.db.exists("DocType", name):
            failures.append(f"DocType ausente: {name}")
    for name in required_pages:
        if not frappe.db.exists("Page", name):
            failures.append(f"Página ausente: {name}")
    for name in ("Proposta Andressa", "Contrato Andressa"):
        if not frappe.db.exists("Print Format", name):
            failures.append(f"Formato de impressão ausente: {name}")
    if not frappe.db.exists("Role", "Andressa Operacional"):
        failures.append("Perfil operacional ausente")
    if failures:
        frappe.throw("Falha no smoke test:\n" + "\n".join(failures))
    return {
        "status": "ok",
        "version": "1.2.10",
        "doctypes": len(required_doctypes),
        "pages": len(required_pages),
        "business_records": {
            "contacts": frappe.db.count("Contato Andressa"),
            "proposals": frappe.db.count("Proposta Andressa"),
            "contracts": frappe.db.count("Contrato Andressa"),
            "receipts": frappe.db.count("Payment Entry", {"docstatus": 1}),
        },
    }
