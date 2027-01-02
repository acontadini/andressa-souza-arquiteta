import frappe
from frappe.model.document import Document
from frappe.utils import flt

# Termos que não podem ser alterados depois da assinatura.
IMMUTABLE_AFTER_SIGNATURE = (
    "proposal", "contact", "client_name", "cpf", "whatsapp", "email",
    "address_line", "address_number", "address_complement", "district",
    "city", "state", "postal_code", "contract_date", "service_start_date",
    "total_amount", "entry_amount",
)


# Dados pessoais exigidos para gerar o contrato. No rascunho podem faltar:
# o "Preparar contrato" cria o rascunho e a Andressa completa na tela.
REQUIRED_BEFORE_GENERATED = {
    "cpf": "CPF",
    "address_line": "Endereço",
    "address_number": "Número",
    "city": "Cidade",
}


def missing_contract_data(doc):
    """Rótulos dos dados pessoais que ainda faltam para gerar o contrato."""
    return [
        label
        for field, label in REQUIRED_BEFORE_GENERATED.items()
        if not str(doc.get(field) or "").strip()
    ]


class ContratoAndressa(Document):
    def validate(self):
        self._validate_values()
        if self.status != "Rascunho":
            missing = missing_contract_data(self)
            if missing:
                frappe.throw(
                    "Complete os dados do cliente antes de gerar o contrato: "
                    + ", ".join(missing)
                    + "."
                )
        self._protect_signed_contract()
        self.entry_balance = max(flt(self.entry_amount) - flt(self.entry_received), 0)

    def _validate_values(self):
        if flt(self.total_amount) <= 0:
            frappe.throw("O valor total deve ser maior que zero.")
        if flt(self.entry_amount) <= 0 or flt(self.entry_amount) > flt(self.total_amount):
            frappe.throw("A entrada deve ser maior que zero e não pode superar o valor total.")
        entries = [row for row in self.installments if row.is_entry]
        if len(entries) != 1:
            frappe.throw("Marque exatamente uma parcela como entrada.")
        schedule_total = sum(flt(row.amount) for row in self.installments)
        if abs(schedule_total - flt(self.total_amount)) > 0.01:
            frappe.throw("A soma das parcelas deve ser igual ao valor total do contrato.")
        if abs(flt(entries[0].amount) - flt(self.entry_amount)) > 0.01:
            frappe.throw("A parcela marcada como entrada deve ter o mesmo valor da entrada.")

    def _protect_signed_contract(self):
        if self.is_new():
            return
        previous = self.get_doc_before_save()
        if not previous or not previous.signed_on:
            return
        changed = [field for field in IMMUTABLE_AFTER_SIGNATURE if self.get(field) != previous.get(field)]
        old_schedule = [(r.installment_number, r.description, str(r.due_date), flt(r.amount), int(r.is_entry)) for r in previous.installments]
        new_schedule = [(r.installment_number, r.description, str(r.due_date), flt(r.amount), int(r.is_entry)) for r in self.installments]
        if old_schedule != new_schedule:
            changed.append("installments")
        if changed:
            frappe.throw("Contrato assinado é imutável. Campos alterados: " + ", ".join(changed))

    def on_update(self):
        if self.signed_on and self.status == "Assinado":
            self.db_set("status", "Aguardando entrada", update_modified=False)
