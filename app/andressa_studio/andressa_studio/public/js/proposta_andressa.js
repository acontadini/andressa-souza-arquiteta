frappe.ui.form.on("Proposta Andressa", {
  refresh(frm) {
    if (frm.doc.contact) loadContactSummary(frm);
  },
  contact(frm) {
    loadContactSummary(frm);
  },
});

async function loadContactSummary(frm) {
  const wrapper = frm.fields_dict.contact_summary?.$wrapper;
  if (!wrapper || !frm.doc.contact) return;
  const selected = frm.doc.contact;
  wrapper.html('<div class="asa-contact-summary">Carregando dados do contato…</div>');
  try {
    const contact = await frappe.db.get_doc("Contato Andressa", selected);
    if (frm.doc.contact !== selected) return;
    const rows = [["Nome", contact.contact_name], ["WhatsApp", contact.whatsapp], ["E-mail", contact.email], ["Cidade", contact.city], ["Serviço desejado", contact.desired_service]]
      .filter(([, value]) => value)
      .map(([label, value]) => `<span><small>${frappe.utils.escape_html(label)}</small>${frappe.utils.escape_html(String(value))}</span>`)
      .join("");
    wrapper.html(`<div class="asa-contact-summary">${rows || "Sem dados adicionais no contato."}</div>`);
  } catch (error) {
    wrapper.html('<div class="asa-contact-summary">Não foi possível carregar os dados do contato.</div>');
  }
}
