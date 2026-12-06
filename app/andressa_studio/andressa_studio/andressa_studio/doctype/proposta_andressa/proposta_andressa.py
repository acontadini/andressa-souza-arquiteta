import secrets

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, getdate, today

DEFAULT_SCOPE = (
    "Levantamento e briefing",
    "Estudo preliminar",
    "Projeto arquitetônico",
    "Imagens em 3D de fachada externa",
    "Imagens em 3D dos ambientes selecionados",
    "Pontos elétricos",
    "Pontos hidráulicos",
    "Projeto hidrossanitário",
    "Escolha de pisos e revestimentos",
    "Escolha de texturas e tecidos: cortinas, papel de parede, tapetes etc.",
    "Projeto executivo de marcenaria",
    "Detalhamento e entrega",
)

LEGACY_DEFAULT_SCOPE = (
    "Levantamento e briefing",
    "Estudo preliminar",
    "Planta arquitetônica",
    "Imagens em 3D",
    "Pontos elétricos e hidráulicos",
    "Marcenaria planejada",
    "Detalhamento e entrega",
)

DEFAULT_COMMERCIAL_TERMS = {
    "revision_terms": "Ajustes previstos em cada etapa serão definidos no contrato.",
    "approval_terms": "O avanço para a etapa seguinte ocorre após aprovação do cliente.",
    "not_included": "Taxas públicas, ART/RRT, execução da obra e serviços fora do escopo.",
    "delivery_terms": "Caderno digital com plantas, detalhamentos, imagens 3D e especificações.",
}


def missing_final_requirements(doc):
    """Return missing business requirements that prevent treating a proposal as final."""
    missing = []
    if not doc.get("contact"):
        missing.append("Cliente não identificado")
    if not any(cint(row.get("included")) for row in (doc.get("scope") or [])):
        missing.append("Nenhum serviço selecionado")
    if flt(doc.get("total_amount")) <= 0:
        missing.append("Valor total não informado")
    if cint(doc.get("installments") or 0) < 1:
        missing.append("Condição de pagamento inválida")
    if not doc.get("proposal_date") or not doc.get("valid_until"):
        missing.append("Datas da proposta e validade obrigatórias")
    elif getdate(doc.get("valid_until")) < getdate(doc.get("proposal_date")):
        missing.append("Validade anterior à data da proposta")
    return missing


class PropostaAndressa(Document):
    def before_insert(self):
        self.acceptance_token = self.acceptance_token or secrets.token_urlsafe(32)
        self.proposal_date = self.proposal_date or today()
        self.valid_until = self.valid_until or add_days(self.proposal_date, 15)
        if self.contact and frappe.db.exists("Contato Andressa", self.contact):
            contact = frappe.db.get_value(
                "Contato Andressa",
                self.contact,
                ["desired_service", "city", "notes"],
                as_dict=True,
            )
            if contact:
                self.project_type = self.project_type or contact.desired_service
                self.project_location = self.project_location or contact.city
                self.project_summary = self.project_summary or contact.notes
        for fieldname, default_value in DEFAULT_COMMERCIAL_TERMS.items():
            if not self.get(fieldname):
                self.set(fieldname, default_value)
        if not self.scope:
            for item in DEFAULT_SCOPE:
                self.append("scope", {"included": 0, "item_name": item})

    def validate(self):
        amount = flt(self.total_amount)
        if self.status == "Rascunho":
            if amount < 0:
                frappe.throw("O valor da proposta nao pode ser negativo.")
            if self.proposal_date and self.valid_until and getdate(self.valid_until) < getdate(self.proposal_date):
                frappe.throw("A validade da proposta nao pode ser anterior a data da proposta.")
            return
        if not self.contact:
            frappe.throw("Identifique o cliente antes de enviar a proposta.")
        if not self.proposal_date or not self.valid_until:
            frappe.throw("Informe a data e a validade antes de enviar a proposta.")
        if getdate(self.valid_until) < getdate(self.proposal_date):
            frappe.throw("A validade da proposta nao pode ser anterior a data da proposta.")
        if amount <= 0:
            frappe.throw("Informe o valor total antes de enviar a proposta.")
        if not any(row.included for row in self.scope):
            frappe.throw("Selecione ao menos um servico antes de enviar a proposta.")
        if self.installments is None or cint(self.installments) < 1:
            frappe.throw("Informe pelo menos uma parcela.")
        if self.status not in ("Rascunho", "Enviada") and not self.acceptance_token:
            frappe.throw("A proposta precisa de um token de rastreabilidade.")

    def on_update(self):
        if self.contact and self.status in ("Enviada", "Aceita", "Contrato preparado"):
            frappe.db.set_value("Contato Andressa", self.contact, "status", "Proposta preparada", update_modified=False)
