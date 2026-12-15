frappe.pages["andressa-recebimentos"].on_page_load = function(wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: "Recebimentos", single_column: true });
  page.asaContent = andressaApp.mount(page, "Recebimentos", "FINANCEIRO", "Recebimentos", "Parcelas previstas, valores recebidos e lembretes em um só lugar.");
};

frappe.pages["andressa-recebimentos"].on_page_show = async function(wrapper) {
  const target = wrapper.page.asaContent;
  target.html('<div class="asa-card">Carregando recebimentos…</div>');
  const rows = await andressaApp.call(`${andressaApp.API.financial}.receivables`);
  const body = rows.map(row => `<tr class="${row.reminder_due ? 'asa-row-alert' : ''}">
    <td><b>${andressaApp.escapeHtml(row.client_name)}</b><br><small>${andressaApp.escapeHtml(row.contract)} · ${andressaApp.escapeHtml(row.description)}</small></td>
    <td>${row.due_date ? frappe.datetime.str_to_user(row.due_date) : "—"}${row.reminder_due ? '<br><span class="asa-pill">Lembrar agora</span>' : ''}</td>
    <td>${andressaApp.money(row.expected)}</td>
    <td>${andressaApp.money(row.received)}</td>
    <td>${andressaApp.money(row.balance)}</td>
    <td><span class="asa-pill">${andressaApp.escapeHtml(row.payment_status)}</span></td>
    <td>${row.reminder_due && row.whatsapp_url ? `<a href="${row.whatsapp_url}" target="_blank" rel="noopener">Lembrar pelo WhatsApp</a><br>` : ''}<a href="/app/contrato-andressa/${encodeURIComponent(row.contract)}">Abrir contrato</a></td>
  </tr>`).join("") || '<tr><td colspan="7">Nenhum recebimento previsto.</td></tr>';
  target.html(`<div class="asa-table-wrap"><table class="asa-table"><thead><tr><th>Cliente / parcela</th><th>Vencimento</th><th>Previsto</th><th>Recebido</th><th>Falta</th><th>Situação</th><th></th></tr></thead><tbody>${body}</tbody></table></div><p style="margin-top:14px;color:#6b7280">O aviso aparece três dias antes de cada vencimento. Nenhuma mensagem é enviada automaticamente: os lembretes só são enviados quando você clica.</p>`);
};
