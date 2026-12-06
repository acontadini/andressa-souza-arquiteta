import secrets

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, flt, today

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


class PropostaAndressa(Document):
    def before_insert(self):
        self.acceptance_token = secrets.token_urlsafe(32)
        self.proposal_date = self.proposal_date or today()
        self.valid_until = self.valid_until or add_days(self.proposal_date, 15)
        if not self.scope:
            for item in DEFAULT_SCOPE:
                self.append("scope", {"included": 0, "item_name": item})

    def validate(self):
        amount = flt(self.total_amount)
        if self.status == "Rascunho":
            if amount < 0:
                frappe.throw("O valor da proposta nao pode ser negativo.")
            return
        if amount <= 0:
            frappe.throw("Informe o valor total antes de enviar a proposta.")
        if not any(row.included for row in self.scope):
            frappe.throw("Selecione ao menos um servico antes de enviar a proposta.")
        if self.installments is not None and self.installments < 1:
            frappe.throw("Informe pelo menos uma parcela.")
        if self.status not in ("Rascunho", "Enviada") and not self.acceptance_token:
            frappe.throw("A proposta precisa de um token de rastreabilidade.")

    def on_update(self):
        if self.contact and self.status in ("Enviada", "Aceita", "Contrato preparado"):
            frappe.db.set_value("Contato Andressa", self.contact, "status", "Proposta preparada", update_modified=False)
