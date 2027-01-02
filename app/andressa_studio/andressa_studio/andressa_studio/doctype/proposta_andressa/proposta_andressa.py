import secrets

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, getdate, today

from andressa_studio.domain import (
    DEFAULT_REMINDER_DAYS,
    default_payment_schedule,
    money,
    validate_payment_schedule,
)

DEFAULT_PAYMENT_MODE = "Entrada + saldo em 30 dias"
CUSTOM_PAYMENT_MODE = "Parcelamento personalizado"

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
    "not_included": (
        "Notas fiscais e impostos\n"
        "Cópias heliográficas, xerográficas, plotagem e fotografias\n"
        "Orçamento da obra\n"
        "Taxas de ART/RRT e aprovações em órgãos públicos\n"
        "Mobiliário não embutido, objetos de decoração e eletrodomésticos\n"
        "Alterações após a aprovação de cada etapa\n"
        "Outros itens não especificados nesta proposta"
    ),
    "delivery_terms": "Caderno digital com plantas, detalhamentos, imagens 3D e especificações.",
}

# Prazos padrão das etapas do projeto (proposta original do Thiago), aplicados
# só quando o campo está vazio — a Andressa pode alterar por proposta.
DEFAULT_DEADLINES = {
    "preliminary_deadline": "até 07 dias úteis após o levantamento",
    "execution_deadline": "20 a 30 dias úteis",
}


# Depois de enviada, a proposta congela: o PDF que o cliente recebeu precisa
# continuar sendo exatamente o que está no sistema. Mudança vira revisão nova
# (api.commercial.create_revision). Status, aceite e contrato seguem livres.
PROTECTED_AFTER_SENT = (
    "contact", "project_title", "project_type", "project_location",
    "project_area", "project_summary", "briefing", "client_needs",
    "project_priorities", "proposal_date", "valid_until", "estimated_days",
    "total_amount", "payment_mode", "entry_amount", "entry_due_date",
    "reminder_days_before", "installments", "payment_notes",
    "preliminary_deadline", "execution_deadline", "revision_terms",
    "approval_terms", "not_included", "delivery_terms",
)

PROTECTED_CHILD_FIELDS = {
    "scope": ("included", "item_name", "description"),
    "payment_schedule": (
        "installment_number", "description", "due_date", "amount",
        "is_entry", "reminder_date",
    ),
}


def _normalized(value):
    if value in (None, ""):
        return ""
    if isinstance(value, float):
        return round(value, 2)
    return str(value)


def frozen_changes(old, new):
    """Campos comerciais alterados em relação à proposta já enviada."""
    changed = [
        field for field in PROTECTED_AFTER_SENT
        if _normalized(old.get(field)) != _normalized(new.get(field))
    ]
    for table, fields in PROTECTED_CHILD_FIELDS.items():
        def rows(doc):
            return [
                tuple(_normalized(row.get(field)) for field in fields)
                for row in (doc.get(table) or [])
            ]
        if rows(old) != rows(new):
            changed.append(table)
    return changed


def _row_dict(row):
    return {
        "amount": row.get("amount"),
        "due_date": row.get("due_date"),
        "is_entry": row.get("is_entry"),
    }


def payment_schedule_errors(doc):
    if flt(doc.get("total_amount")) <= 0:
        return []
    return validate_payment_schedule(
        doc.get("total_amount"),
        [_row_dict(row) for row in (doc.get("payment_schedule") or [])],
    )


def missing_final_requirements(doc):
    """Return missing business requirements that prevent treating a proposal as final."""
    missing = []
    if not doc.get("contact"):
        missing.append("Cliente não identificado")
    if not doc.get("project_type"):
        missing.append("Tipo de projeto não informado")
    if not doc.get("project_location"):
        missing.append("Localização do projeto não informada")
    if not doc.get("project_area"):
        missing.append("Área aproximada não informada")
    if not doc.get("project_summary"):
        missing.append("Descrição do projeto não informada")
    if not doc.get("briefing"):
        missing.append("Briefing não informado")
    if not doc.get("client_needs"):
        missing.append("Necessidades e expectativas não informadas")
    if not doc.get("project_priorities"):
        missing.append("Prioridades do projeto não informadas")
    if not any(cint(row.get("included")) for row in (doc.get("scope") or [])):
        missing.append("Nenhum serviço selecionado")
    if flt(doc.get("total_amount")) <= 0:
        missing.append("Valor total não informado")
    if not doc.get("proposal_date") or not doc.get("valid_until"):
        missing.append("Datas da proposta e validade obrigatórias")
    elif getdate(doc.get("valid_until")) < getdate(doc.get("proposal_date")):
        missing.append("Validade anterior à data da proposta")
    missing.extend(payment_schedule_errors(doc))
    return missing


class PropostaAndressa(Document):
    def before_insert(self):
        self.acceptance_token = self.acceptance_token or secrets.token_urlsafe(32)
        self.proposal_date = self.proposal_date or today()
        self.valid_until = self.valid_until or add_days(self.proposal_date, 15)
        self.payment_mode = self.payment_mode or DEFAULT_PAYMENT_MODE
        self.entry_due_date = self.entry_due_date or self.proposal_date
        self.reminder_days_before = DEFAULT_REMINDER_DAYS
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
                self.briefing = self.briefing or contact.notes
                self.client_needs = self.client_needs or contact.notes
        for fieldname, default_value in DEFAULT_COMMERCIAL_TERMS.items():
            if not self.get(fieldname):
                self.set(fieldname, default_value)
        for fieldname, default_value in DEFAULT_DEADLINES.items():
            if not self.get(fieldname):
                self.set(fieldname, default_value)
        if not self.scope:
            for item in DEFAULT_SCOPE:
                self.append("scope", {"included": 0, "item_name": item})
        self._sync_payment_schedule()

    def before_save(self):
        # Preenche Briefing e Necessidades a partir das Observações do contato,
        # em qualquer status e somente quando o campo está vazio: nunca
        # sobrescreve texto já digitado. Corrige também propostas já criadas
        # (ex.: ASA-PROP-2026-00001) no próximo Salvar.
        if self.status != "Rascunho":
            return
        if (self.briefing and self.client_needs) or not self.contact:
            return
        if not frappe.db.exists("Contato Andressa", self.contact):
            return
        notes = frappe.db.get_value("Contato Andressa", self.contact, "notes")
        if notes:
            self.briefing = self.briefing or notes
            self.client_needs = self.client_needs or notes

    def _sync_payment_schedule(self):
        # Proposta enviada está congelada: nem a sincronização de parcelas
        # pode mexer nela ao registrar aceite ou preparar contrato.
        if self.status != "Rascunho" and not self.is_new():
            return
        self.reminder_days_before = DEFAULT_REMINDER_DAYS
        if flt(self.total_amount) <= 0:
            self.installments = len(self.payment_schedule or []) or 2
            return

        if (self.payment_mode or DEFAULT_PAYMENT_MODE) == DEFAULT_PAYMENT_MODE:
            if not self.entry_due_date:
                self.entry_due_date = self.proposal_date or today()
            try:
                rows = default_payment_schedule(
                    self.total_amount,
                    self.entry_amount,
                    self.entry_due_date,
                    self.reminder_days_before,
                )
            except ValueError:
                frappe.throw("O valor da entrada deve ser maior que zero e menor que o valor total.")
            self.set("payment_schedule", [])
            for row in rows:
                self.append("payment_schedule", {**row, "amount": float(row["amount"])})
            self.entry_amount = float(rows[0]["amount"])
            self.installments = 2
            return

        rows = list(self.payment_schedule or [])
        for index, row in enumerate(rows, 1):
            row.installment_number = index
            row.description = row.description or ("Entrada" if row.is_entry else f"Parcela {index}")
            if row.due_date:
                row.reminder_date = add_days(row.due_date, -DEFAULT_REMINDER_DAYS)
        self.installments = len(rows)
        entry = next((row for row in rows if cint(row.is_entry)), None)
        if entry:
            self.entry_amount = entry.amount
            self.entry_due_date = entry.due_date

    def validate(self):
        self._sync_payment_schedule()
        if not self.is_new():
            before = self.get_doc_before_save()
            if before and before.status != "Rascunho" and frozen_changes(before, self):
                frappe.throw(
                    "Proposta enviada está congelada para o PDF do cliente "
                    "continuar válido. Use \u201cCriar revisão\u201d para gerar "
                    "uma proposta nova editável."
                )
        amount = flt(self.total_amount)
        if amount < 0:
            frappe.throw("O valor da proposta não pode ser negativo.")
        if self.proposal_date and self.valid_until and getdate(self.valid_until) < getdate(self.proposal_date):
            frappe.throw("A validade da proposta não pode ser anterior à data da proposta.")

        schedule_errors = payment_schedule_errors(self)
        if self.status == "Rascunho":
            return
        if not self.contact:
            frappe.throw("Identifique o cliente antes de enviar a proposta.")
        if not self.proposal_date or not self.valid_until:
            frappe.throw("Informe a data e a validade antes de enviar a proposta.")
        if amount <= 0:
            frappe.throw("Informe o valor total antes de enviar a proposta.")
        if not any(row.included for row in self.scope):
            frappe.throw("Selecione ao menos um serviço antes de enviar a proposta.")
        if schedule_errors:
            frappe.throw("Corrija o cronograma de pagamento: " + " ".join(schedule_errors))
        if self.status not in ("Rascunho", "Enviada") and not self.acceptance_token:
            frappe.throw("A proposta precisa de um token de rastreabilidade.")

    def on_update(self):
        if self.contact and self.status in ("Enviada", "Aceita", "Contrato preparado"):
            frappe.db.set_value("Contato Andressa", self.contact, "status", "Proposta preparada", update_modified=False)
