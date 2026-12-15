frappe.ui.form.on("Proposta Andressa", {
  refresh(frm) {
    if (frm.doc.contact) loadContactSummary(frm);
    configurePaymentFields(frm);
    if (!frm.is_new() && frm.doc.total_amount && !(frm.doc.payment_schedule || []).length) {
      rebuildDefaultSchedule(frm);
    }
  },
  contact(frm) {
    loadContactSummary(frm);
  },
  total_amount(frm) {
    if (isDefaultPayment(frm)) rebuildDefaultSchedule(frm);
  },
  entry_amount(frm) {
    if (isDefaultPayment(frm)) rebuildDefaultSchedule(frm);
  },
  entry_due_date(frm) {
    if (isDefaultPayment(frm)) rebuildDefaultSchedule(frm);
  },
  proposal_date(frm) {
    if (!frm.doc.entry_due_date) frm.set_value("entry_due_date", frm.doc.proposal_date);
  },
  payment_mode(frm) {
    configurePaymentFields(frm);
    if (isDefaultPayment(frm)) rebuildDefaultSchedule(frm);
    else renumberCustomSchedule(frm);
  },
  validate(frm) {
    if (isDefaultPayment(frm)) rebuildDefaultSchedule(frm);
    else normalizeCustomSchedule(frm);
  },
});

frappe.ui.form.on("Parcela Proposta", {
  payment_schedule_add(frm) { normalizeCustomSchedule(frm); },
  payment_schedule_remove(frm) { normalizeCustomSchedule(frm); },
  due_date(frm, cdt, cdn) {
    const row = locals[cdt][cdn];
    if (row.due_date) frappe.model.set_value(cdt, cdn, "reminder_date", frappe.datetime.add_days(row.due_date, -3));
  },
  is_entry(frm) { normalizeCustomSchedule(frm); },
  amount(frm) { updateScheduleSummary(frm); },
});

function isDefaultPayment(frm) {
  return (frm.doc.payment_mode || "Entrada + saldo em 30 dias") === "Entrada + saldo em 30 dias";
}

function configurePaymentFields(frm) {
  const standard = isDefaultPayment(frm);
  frm.toggle_enable("entry_amount", standard);
  frm.toggle_enable("entry_due_date", standard);
  frm.toggle_enable("payment_schedule", !standard);
  frm.set_df_property("payment_schedule", "description", standard
    ? "Calculado automaticamente: entrada e saldo 30 dias depois, com lembrete interno 3 dias antes."
    : "Informe livremente valores e vencimentos. A soma deve ser igual ao valor total e uma parcela deve ser marcada como entrada.");
}

function roundMoney(value) {
  return Math.round((Number(value || 0) + Number.EPSILON) * 100) / 100;
}

function rebuildDefaultSchedule(frm, resetEntry) {
  if (frm.__asaPaymentSync) return;
  const total = roundMoney(frm.doc.total_amount);
  if (total <= 0) return;
  frm.__asaPaymentSync = true;
  try {
    let entry = roundMoney(frm.doc.entry_amount);
    if (resetEntry || entry <= 0 || entry >= total) entry = roundMoney(total / 2);
    const entryDate = frm.doc.entry_due_date || frm.doc.proposal_date || frappe.datetime.get_today();
    const secondDate = frappe.datetime.add_days(entryDate, 30);
    frm.doc.entry_amount = entry;
    frm.doc.entry_due_date = entryDate;
    frm.doc.installments = 2;
    frm.clear_table("payment_schedule");
    const first = frm.add_child("payment_schedule", {
      installment_number: 1,
      description: "Entrada",
      due_date: entryDate,
      amount: entry,
      is_entry: 1,
      reminder_date: frappe.datetime.add_days(entryDate, -3),
    });
    const second = frm.add_child("payment_schedule", {
      installment_number: 2,
      description: "Saldo em 30 dias",
      due_date: secondDate,
      amount: roundMoney(total - entry),
      is_entry: 0,
      reminder_date: frappe.datetime.add_days(secondDate, -3),
    });
    ["entry_amount", "entry_due_date", "installments", "payment_schedule"].forEach(fieldname => frm.refresh_field(fieldname));
    updateScheduleSummary(frm);
  } finally {
    frm.__asaPaymentSync = false;
  }
}

function renumberCustomSchedule(frm) {
  (frm.doc.payment_schedule || []).forEach((row, index) => {
    row.installment_number = index + 1;
    if (!row.description) row.description = row.is_entry ? "Entrada" : `Parcela ${index + 1}`;
    if (row.due_date) row.reminder_date = frappe.datetime.add_days(row.due_date, -3);
  });
  frm.doc.installments = (frm.doc.payment_schedule || []).length;
  ["installments", "payment_schedule"].forEach(fieldname => frm.refresh_field(fieldname));
  updateScheduleSummary(frm);
}

function normalizeCustomSchedule(frm) {
  if (isDefaultPayment(frm)) return;
  renumberCustomSchedule(frm);
  const entries = (frm.doc.payment_schedule || []).filter(row => Number(row.is_entry || 0));
  if (entries.length === 1) {
    frm.doc.entry_amount = entries[0].amount;
    frm.doc.entry_due_date = entries[0].due_date;
  }
}

function updateScheduleSummary(frm) {
  const total = roundMoney(frm.doc.total_amount);
  const scheduled = roundMoney((frm.doc.payment_schedule || []).reduce((sum, row) => sum + Number(row.amount || 0), 0));
  const difference = roundMoney(total - scheduled);
  frm.dashboard.clear_comment();
  if (!total) return;
  const ok = Math.abs(difference) <= 0.01;
  const message = ok
    ? `Cronograma conferido: ${format_currency(scheduled)} em ${(frm.doc.payment_schedule || []).length} parcela(s).`
    : `Cronograma incompleto: faltam ${format_currency(difference)} para corresponder ao valor total.`;
  frm.dashboard.add_comment(message, ok ? "green" : "orange", true);
}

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
