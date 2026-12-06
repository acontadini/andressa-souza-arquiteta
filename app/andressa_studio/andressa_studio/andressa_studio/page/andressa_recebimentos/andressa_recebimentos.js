frappe.pages["andressa-recebimentos"].on_page_load = function(wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: "Recebimentos", single_column: true });
  page.asaContent = andressaApp.mount(page, "Recebimentos", "FINANCEIRO", "Recebimentos", "Entradas previstas, valores recebidos e saldos em um só lugar.");
};
frappe.pages["andressa-recebimentos"].on_page_show = async function(wrapper) {
  const target = wrapper.page.asaContent;
  target.html('<div class="asa-card">Carregando recebimentos…</div>');
  const rows = await andressaApp.call(`${andressaApp.API.financial}.receivables`);
  target.html(`<div class="asa-table-wrap"><table class="asa-table"><thead><tr><th>Cliente</th><th>Vencimento</th><th>Previsto</th><th>Recebido</th><th>Falta</th><th>Situação</th><th></th></tr></thead><tbody>${rows.map(row => `<tr><td><b>${andressaApp.escapeHtml(row.client_name)}</b><br><small>${andressaApp.escapeHtml(row.name)}</small></td><td>${row.due_date ? frappe.datetime.str_to_user(row.due_date) : "—"}</td><td>${andressaApp.money(row.entry_amount)}</td><td>${andressaApp.money(row.entry_received)}</td><td>${andressaApp.money(row.entry_balance)}</td><td><span class="asa-pill">${andressaApp.escapeHtml(row.payment_status)}</span></td><td><a href="/app/contrato-andressa/${encodeURIComponent(row.name)}">Abrir contrato</a></td></tr>`).join("") || '<tr><td colspan="7">Nenhum recebimento previsto.</td></tr>'}</tbody></table></div><p style="margin-top:14px;color:#6b7280">Lembretes aparecem no contrato três dias antes do vencimento e só são enviados quando você clica em “Lembrar pelo WhatsApp”.</p>`);
};
