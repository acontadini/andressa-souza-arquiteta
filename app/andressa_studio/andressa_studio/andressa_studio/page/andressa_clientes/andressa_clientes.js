frappe.pages["andressa-clientes"].on_page_load = function(wrapper) {
  const page = frappe.ui.make_app_page({ parent: wrapper, title: "Clientes", single_column: true });
  page.asaContent = andressaApp.mount(page, "Clientes", "COMERCIAL", "Clientes", "Pessoas convertidas somente depois da assinatura do contrato.");
};
frappe.pages["andressa-clientes"].on_page_show = async function(wrapper) {
  const rows = await andressaApp.call(`${andressaApp.API.dashboard}.clients`);
  wrapper.page.asaContent.html(`<div class="asa-table-wrap"><table class="asa-table"><thead><tr><th>Cliente</th><th>Tipo</th><th>Região</th><th>Atualizado</th><th></th></tr></thead><tbody>${rows.map(row => `<tr><td><b>${andressaApp.escapeHtml(row.customer_name)}</b></td><td>${andressaApp.escapeHtml(row.customer_type || "Pessoa física")}</td><td>${andressaApp.escapeHtml(row.territory || "—")}</td><td>${frappe.datetime.str_to_user(row.modified)}</td><td><a href="/app/customer/${encodeURIComponent(row.name)}">Abrir</a></td></tr>`).join("") || '<tr><td colspan="5">Nenhum cliente ainda.</td></tr>'}</tbody></table></div>`);
};
