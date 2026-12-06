import frappe
from frappe.model.document import Document

class ContaaPagarAndressa(Document):
    def validate(self):
        if self.status == "Paga" and not self.paid_on:
            self.paid_on = frappe.utils.today()
        if self.status != "Paga":
            self.paid_on = None
