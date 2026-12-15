frappe.pages["andressa-painel-dia"].on_page_load = function(wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: "Painel do dia", single_column: true });
  page.asaContent = andressaApp.mount(page, "Painel do dia", "VISÃO DO ESCRITÓRIO", "Painel do dia", "O essencial para trabalhar hoje, sem o ruído de um ERP.");
};

frappe.pages["andressa-painel-dia"].on_page_show = async function(wrapper) {
  const target = wrapper.page.asaContent;
  target.html('<div class="asa-card">Carregando painel do dia…</div>');
  const data = await andressaApp.call(`${andressaApp.API.dashboard}.daily_panel`);
  const rows = data.receivables_today || [];
  const nextRows = data.receivables_next_7_days || [];
  const proposals = data.pending_proposals || [];
  const projects = data.active_projects || [];
  const contacts = data.stale_contacts || [];
  const month = data.month_summary || {};
  target.html(`${section("Hoje", receivablesTable(rows))}
  ${section("Próximos 7 dias", receivablesTable(nextRows))}
  ${section("Propostas aguardando aceite", proposals.length ? `<div class="asa-card"><div class="asa-list">${proposals.map(p => `<div class="asa-list-row"><div><b>${andressaApp.escapeHtml(p.client_name || p.name)}</b><small>${andressaApp.escapeHtml(p.name)} · enviada há ${p.days_since_sent == null ? "—" : p.days_since_sent + " dia(s)"}</small></div><span>${andressaApp.money(p.total_amount)}</span><span class="asa-pill">Aguardando aceite</span><a href="/app/proposta-andressa/${encodeURIComponent(p.name)}">Abrir</a></div>`).join("")}</div></div>` : emptyCard())}
  ${section("Projetos ativos", projects.length ? `<div class="asa-card"><div class="asa-list">${projects.map(p => `<div class="asa-list-row"><div><b>${andressaApp.escapeHtml(p.project_name || p.name)}</b><small>${andressaApp.escapeHtml(p.customer || "Cliente")}</small></div><span>${Number(p.percent_complete || 0)}% concluído</span><span class="asa-pill">Em andamento</span><a href="/app/project/${encodeURIComponent(p.name)}">Abrir</a></div>`).join("")}</div></div>` : emptyCard())}
  ${section("Este mês", `<div class="asa-card"><div class="asa-list"><div class="asa-list-row"><div><b>Previsto</b><small>Recebimentos com vencimento neste mês</small></div><span>${andressaApp.money(month.expected)}</span></div><div class="asa-list-row"><div><b>Recebido</b><small>Valores já recebidos neste mês</small></div><span>${andressaApp.money(month.received)}</span></div></div></div>`)}
  ${section("Contatos pendentes", contacts.length ? `<div class="asa-card"><div class="asa-list">${contacts.map(c => `<div class="asa-list-row"><div><b>${andressaApp.escapeHtml(c.contact_name || c.name)}</b><small>${andressaApp.escapeHtml(c.status || "")} · sem retorno há ${c.days_since_update == null ? "—" : c.days_since_update + " dia(s)"}</small></div><a href="/app/contato-andressa/${encodeURIComponent(c.name)}">Abrir</a></div>`).join("")}</div></div>` : emptyCard())}
  <p style="margin-top:14px;color:#6b7280">Nenhuma mensagem é enviada automaticamente: os lembretes só são enviados quando você clica.</p>`);
};

function section(title, body) {
  return `<div class="asa-section-title"><h2>${title}</h2></div>${body}`;
}

function emptyCard() {
  return '<div class="asa-card"><div class="asa-card-empty">Nenhum item.</div></div>';
}

function receivablesTable(rows) {
  if (!rows.length) return emptyCard();
  const body = rows.map(row => `<tr class="${row.reminder_due ? 'asa-row-alert' : ''}">
    <td><b>${andressaApp.escapeHtml(row.client_name)}</b><br><small>${andressaApp.escapeHtml(row.contract)} · ${andressaApp.escapeHtml(row.description)}</small></td>
    <td>${row.due_date ? frappe.datetime.str_to_user(row.due_date) : "—"}${row.reminder_due ? '<br><span class="asa-pill">Lembrar agora</span>' : ''}</td>
    <td>${andressaApp.money(row.expected)}</td>
    <td>${andressaApp.money(row.received)}</td>
    <td>${andressaApp.money(row.balance)}</td>
    <td><span class="asa-pill">${andressaApp.escapeHtml(row.payment_status)}</span></td>
    <td>${row.reminder_due && row.whatsapp_url ? `<a href="${row.whatsapp_url}" target="_blank" rel="noopener">Lembrar pelo WhatsApp</a><br>` : ''}<a href="/app/contrato-andressa/${encodeURIComponent(row.contract)}">Abrir contrato</a></td>
  </tr>`).join("");
  return `<div class="asa-table-wrap"><table class="asa-table"><thead><tr><th>Cliente / parcela</th><th>Vencimento</th><th>Previsto</th><th>Recebido</th><th>Falta</th><th>Situação</th><th></th></tr></thead><tbody>${body}</tbody></table></div>`;
}
