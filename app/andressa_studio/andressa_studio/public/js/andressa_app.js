(() => {
  "use strict";

  const ROLE = "Andressa Operacional";
  const API = {
    commercial: "andressa_studio.api.commercial",
    financial: "andressa_studio.api.financial",
    dashboard: "andressa_studio.api.dashboard",
  };
  const PROPOSAL_SERVICES = [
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
  ];

  const escapeHtml = (value) => String(value ?? "").replace(/[&<>'"]/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[char]));
  const operational = () => (frappe.user_roles || []).includes(ROLE) && frappe.session.user !== "Administrator";
  const call = (method, args = {}) => frappe.call({ method, args }).then((r) => r.message);
  const go = (doctype, name) => frappe.set_route("Form", doctype, name);

  const navigation = [
    ["COMERCIAL", [["Painel do dia", "/app/andressa-painel-dia"], ["Contatos", "/app/contato-andressa"], ["Propostas", "/app/proposta-andressa"], ["Contratos", "/app/contrato-andressa"], ["Clientes", "/app/andressa-clientes"]]],
    ["ESCRITÓRIO", [["Projetos", "/app/project"], ["Tarefas", "/app/task"], ["Agenda", "/app/calendar/Event"]]],
    ["FINANCEIRO", [["Recebimentos", "/app/andressa-recebimentos"], ["Contas a pagar", "/app/conta-a-pagar-andressa"]]],
    ["MARKETING", [["Banco de conteúdo", "/app/banco-de-conteudo"], ["Publicações", "/app/publicacao-andressa"]]],
  ];

  function brand() {
    return `<a class="asa-brand" href="/app/andressa-inicio"><img src="/assets/andressa_studio/images/andressa-logo.svg" alt="Andressa Souza Arquiteta"><span><b>ANDRESSA SOUZA</b><small>ARQUITETA</small></span></a>`;
  }

  function shell(active, eyebrow, title, subtitle, actions = "") {
    const nav = navigation.map(([section, links]) => `<div class="asa-nav-section"><span>${section}</span>${links.map(([label, href]) => `<a class="${active === label ? "is-active" : ""}" href="${href}">${escapeHtml(label)}</a>`).join("")}</div>`).join("");
    return `<div class="asa-shell"><aside class="asa-sidebar">${brand()}<a class="asa-home ${active === "Início" ? "is-active" : ""}" href="/app/andressa-inicio">Início</a>${nav}<div class="asa-admin-link"><a href="/app/integracoes-andressa">Integrações opcionais</a></div></aside><main class="asa-main"><header class="asa-page-head"><div><span>${escapeHtml(eyebrow)}</span><h1>${escapeHtml(title)}</h1><p>${escapeHtml(subtitle)}</p></div><div class="asa-actions">${actions}</div></header><div class="asa-content"></div></main></div>`;
  }

  function mount(page, active, eyebrow, title, subtitle, actions = "") {
    page.main.html(shell(active, eyebrow, title, subtitle, actions));
    return page.main.find(".asa-content");
  }

  function money(value) {
    return new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(Number(value || 0));
  }

  window.andressaApp = { API, escapeHtml, call, go, mount, money, operational, navigation };

  function applyOperationalMode() {
    document.body.classList.toggle("asa-operational", operational());
    if (!operational()) return;
    translateOperationalLabels();
    const route = (frappe.get_route && frappe.get_route()) || [];
    renderOperationalNav(route);
    if (!route.length || route[0] === "Workspaces" || (route[0] === "workspace" && !route[1])) {
      frappe.set_route("andressa-inicio");
    }
  }

  function renderOperationalNav(route) {
    if (!document.body) return;
    const customPage = route[0] === "andressa-inicio" || route[0] === "andressa-clientes" || route[0] === "andressa-recebimentos" || route[0] === "andressa-painel-dia";
    let bar = document.querySelector(".asa-context-nav");
    if (customPage) { if (bar) bar.remove(); return; }
    if (!bar) {
      bar = document.createElement("nav");
      bar.className = "asa-context-nav";
      bar.setAttribute("aria-label", "Navegação principal");
      document.body.prepend(bar);
    }
    const links = navigation.flatMap(([, items]) => items).filter(([, href]) => !["/app/project", "/app/task", "/app/calendar/Event", "/app/conta-a-pagar-andressa", "/app/banco-de-conteudo", "/app/publicacao-andressa"].includes(href));
    const routeText = route.join("/").toLowerCase().replaceAll(" ", "-");
    const routeLabel = routeText.includes("andressa-painel-dia") ? "Painel do dia"
      : routeText.includes("contato-andressa") ? "Contatos"
      : routeText.includes("proposta-andressa") ? "Propostas"
      : routeText.includes("contrato-andressa") ? "Contratos"
      : routeText.includes("andressa-clientes") ? "Clientes"
      : routeText.includes("andressa-recebimentos") ? "Recebimentos"
      : links.find(([, href]) => routeText.startsWith(href.replace("/app/", "").toLowerCase()))?.[0] || "Área de trabalho";
    const area = ["Contatos", "Propostas", "Contratos", "Clientes"].includes(routeLabel) ? "Comercial" : routeLabel === "Recebimentos" ? "Financeiro" : "Escritório";
    bar.innerHTML = `${brand()}<div class="asa-context-links"><a href="/app/andressa-inicio">Início</a><span>›</span><span>${escapeHtml(area)}</span><span>›</span><span aria-current="page">${escapeHtml(routeLabel)}</span></div>${links.map(([label, href]) => `<a href="${href}">${escapeHtml(label)}</a>`).join("")}`;
  }

  function translateOperationalLabels() {
    const labels = new Map([["Save", "Salvar"], ["Comments", "Comentários"], ["Add Row", "Adicionar item"], ["Attach File", "Anexar arquivo"], ["Submit", "Confirmar"], ["Cancel", "Cancelar"], ["Close", "Fechar"], ["Contato Andressa", "Contatos"], ["Proposta Andressa", "Propostas"], ["Contrato Andressa", "Contratos"]]);
    const translate = (element) => {
      const current = element.matches("input") ? element.getAttribute("placeholder") : element.textContent.trim();
      if (!labels.has(current)) return;
      if (element.matches("input")) element.setAttribute("placeholder", labels.get(current));
      else element.textContent = labels.get(current);
    };
    const apply = (root) => {
      if (root.matches?.("button, .breadcrumb-item, h4, input[placeholder]")) translate(root);
      root.querySelectorAll?.("button, .breadcrumb-item, h4, input[placeholder]").forEach(translate);
    };
    apply(document.body);
    window.setTimeout(() => apply(document.body), 250);
  }

  $(document).ready(() => {
    applyOperationalMode();
    if (frappe.router && frappe.router.on) frappe.router.on("change", applyOperationalMode);
  });

  frappe.ui.form.on("Contato Andressa", {
    refresh(frm) {
      if (frm.is_new()) return;
      frm.add_custom_button("Criar proposta", async () => {
        const result = await call(`${API.commercial}.create_proposal`, { contact: frm.doc.name });
        go("Proposta Andressa", result.name);
      });
    },
  });

  frappe.ui.form.on("Proposta Andressa", {
    refresh: async function (frm) {
      frm.page.wrapper.addClass("asa-proposal-form");
      if (frm.doc.contact) renderProposalContactSummary(frm);
      if (frm.is_new() && frm.doc.contact) prefillProposalFromContact(frm);
      renderProposalScopePicker(frm);
      if (frm.is_new()) return;
      const context = await call(`${API.commercial}.proposal_context`, { proposal: frm.doc.name });
      const isDraft = frm.doc.status === "Rascunho";
      if (isDraft && context.is_complete) {
        frm.set_intro("Proposta completa: baixe o PDF final e marque como enviada. Depois de enviada ela congela, e o aceite do cliente chega pelo botão de WhatsApp da última página do PDF.", "blue");
      } else if (isDraft) {
        frm.set_intro("Rascunho em elaboração: a prévia do PDF sai identificada como incompleta e sem botão de aceite até preencher todos os itens.", "orange");
      } else {
        frm.set_intro(`Proposta ${frm.doc.status.toLowerCase()} e congelada: o PDF baixado é sempre o mesmo que o cliente recebeu. Para mudar qualquer valor, use "Criar revisão". Código de conferência do aceite: ${context.acceptance_code}.`, "blue");
        for (const field of ["contact", "project_title", "project_type", "project_location", "project_area", "project_summary", "briefing", "client_needs", "project_priorities", "proposal_date", "valid_until", "estimated_days", "total_amount", "payment_mode", "entry_amount", "entry_due_date", "installments", "payment_notes", "preliminary_deadline", "execution_deadline", "revision_terms", "approval_terms", "not_included", "delivery_terms", "scope", "payment_schedule"]) {
          frm.set_df_property(field, "read_only", 1);
        }
      }
      frm.add_custom_button("Visualizar proposta", () => window.open(context.print_url, "_blank", "noopener"));
      if (isDraft && !context.is_complete) {
        frm.add_custom_button("Gerar prévia do PDF", () => window.open(context.pdf_url, "_blank", "noopener"));
      }
      if (isDraft && context.is_complete) {
        frm.add_custom_button("Baixar PDF e marcar como enviada", async () => {
          if (frm.is_dirty()) await frm.save();
          const sentContext = await call(`${API.commercial}.mark_proposal_sent`, { proposal: frm.doc.name });
          window.open(sentContext.sent_pdf_url || context.pdf_url, "_blank", "noopener");
          frappe.msgprint("Proposta marcada como enviada e congelada, com o PDF final anexado nela. Anexe o PDF baixado na conversa do WhatsApp que vai abrir.");
          if (sentContext?.whatsapp_url) {
            window.open(sentContext.whatsapp_url, "_blank", "noopener");
          }
          await frm.reload_doc();
        });
      }
      if (!isDraft) {
        frm.add_custom_button("Baixar PDF enviado", async () => {
          const sent = await call(`${API.commercial}.ensure_sent_pdf`, { proposal: frm.doc.name });
          window.open(sent.file_url || context.pdf_url, "_blank", "noopener");
        });
      }
      if (frm.doc.status === "Enviada") {
        frm.add_custom_button("Registrar aceite", async () => {
          await call(`${API.commercial}.register_acceptance`, { proposal: frm.doc.name });
          await frm.reload_doc();
        });
      }
      if (frm.doc.status === "Aceita") {
        frm.add_custom_button("Preparar contrato", async () => {
          const result = await call(`${API.commercial}.prepare_contract`, { proposal: frm.doc.name });
          go("Contrato Andressa", result.name);
        });
      }
      if (!isDraft) {
        frm.add_custom_button("Criar revisão", async () => {
          const result = await call(`${API.commercial}.create_revision`, { proposal: frm.doc.name });
          go("Proposta Andressa", result.name);
        });
      }
    },
    contact(frm) {
      if (frm.doc.contact) {
        renderProposalContactSummary(frm);
        prefillProposalFromContact(frm);
      }
    },
  });

  async function prefillProposalFromContact(frm) {
    // Preenche os campos da proposta a partir do contato escolhido, somente
    // quando o campo está vazio: nunca sobrescreve texto já digitado. A
    // Andressa pode alterar qualquer valor depois — o preenchimento só
    // adianta o trabalho. Protege contra corrida: só aplica se o contato
    // selecionado ainda for o mesmo após a leitura.
    const selected = frm.doc.contact;
    if (!selected) return;
    try {
      const contact = await frappe.db.get_doc("Contato Andressa", selected);
      if (frm.doc.contact !== selected) return;
      const prefill = [
        ["project_type", contact.desired_service],
        ["project_location", contact.city],
        ["project_summary", contact.notes],
        ["briefing", contact.notes],
        ["client_needs", contact.notes],
      ];
      for (const [fieldname, value] of prefill) {
        if (value && !frm.doc[fieldname]) await frm.set_value(fieldname, value);
      }
    } catch (error) {
      // Sem contato ou sem acesso: deixa os campos para preenchimento manual.
    }
  }

  async function renderProposalContactSummary(frm) {
    const wrapper = frm.fields_dict.contact_summary?.$wrapper;
    if (!wrapper) return;
    const selected = frm.doc.contact;
    wrapper.html('<div class="asa-contact-summary">Carregando dados do contato…</div>');
    try {
      const contact = await frappe.db.get_doc("Contato Andressa", selected);
      if (frm.doc.contact !== selected) return;
      const rows = [["Nome", contact.contact_name], ["WhatsApp", contact.whatsapp], ["E-mail", contact.email], ["Cidade", contact.city], ["Serviço desejado", contact.desired_service]]
        .filter(([, value]) => value)
        .map(([label, value]) => `<span><small>${escapeHtml(label)}</small>${escapeHtml(String(value))}</span>`)
        .join("");
      wrapper.html(`<div class="asa-contact-summary">${rows || "Sem dados adicionais no contato."}</div>`);
    } catch (error) {
      wrapper.html('<div class="asa-contact-summary">Não foi possível carregar os dados do contato.</div>');
    }
  }

  function renderProposalScopePicker(frm) {
    const wrapper = frm.fields_dict.scope_picker?.$wrapper;
    if (!wrapper) return;
    const selected = new Set((frm.doc.scope || []).filter((row) => Number(row.included) === 1).map((row) => row.item_name));
    const frozen = !frm.is_new() && frm.doc.status !== "Rascunho";
    wrapper.html(`<div class="asa-scope-picker">${PROPOSAL_SERVICES.map((service) => `<label class="asa-scope-option"><input type="checkbox" class="asa-scope-checkbox" data-service="${escapeHtml(service)}" ${selected.has(service) ? "checked" : ""} ${frozen ? "disabled" : ""}><span>${escapeHtml(service)}</span></label>`).join("")}</div>`);
    wrapper.find(".asa-scope-checkbox").on("change", function () {
      let row = (frm.doc.scope || []).find((item) => item.item_name === this.dataset.service);
      if (!row) {
        row = frappe.model.add_child(frm.doc, "Item Escopo Proposta", "scope");
        row.item_name = this.dataset.service;
      }
      row.included = this.checked ? 1 : 0;
      frm.dirty();
    });
  }

  frappe.ui.form.on("Contrato Andressa", {
    refresh: async function (frm) {
      if (frm.is_new()) return;
      const context = await call(`${API.commercial}.contract_context`, { contract: frm.doc.name });
      if (frm.doc.status === "Rascunho" && (context.missing_fields || []).length) {
        frm.set_intro(`Contrato em rascunho: complete ${context.missing_fields.join(", ")} para gerar o PDF.`, "orange");
      }
      frm.add_custom_button("Gerar PDF", async () => {
        if (frm.is_dirty()) await frm.save();
        const fresh = await call(`${API.commercial}.contract_context`, { contract: frm.doc.name });
        if ((fresh.missing_fields || []).length) {
          frappe.msgprint(`Complete os dados do cliente antes de gerar o contrato: ${fresh.missing_fields.join(", ")}.`);
          return;
        }
        await call(`${API.commercial}.mark_contract_generated`, { contract: frm.doc.name });
        window.open(context.pdf_url, "_blank", "noopener");
        await frm.reload_doc();
      });
      if (["Gerado", "Enviado", "Aguardando assinatura"].includes(frm.doc.status)) {
        frm.add_custom_button("Registrar assinatura", () => signatureDialog(frm));
      }
      if (frm.doc.signed_on && Number(frm.doc.entry_balance || 0) > 0) {
        frm.add_custom_button("Registrar recebimento", () => receiptDialog(frm));
      }
      if (context.reminder_due) {
        frm.add_custom_button("Lembrar pelo WhatsApp", () => window.open(context.whatsapp_url, "_blank", "noopener"));
        frm.add_custom_button("Marcar lembrete concluído", async () => {
          await call(`${API.commercial}.complete_reminder`, { contract: frm.doc.name, installment: context.reminder_installment });
          await frm.reload_doc();
        });
      }
      if (frm.doc.signed_on && Number(frm.doc.entry_balance || 0) <= 0 && !frm.doc.project) {
        frm.add_custom_button("Iniciar projeto", async () => {
          const result = await call(`${API.financial}.create_project`, { contract: frm.doc.name });
          go("Project", result.name);
        });
      }
      if (frm.doc.signed_on) {
        frm.set_read_only();
        frm.disable_save();
      }
    },
  });

  function signatureDialog(frm) {
    const dialog = new frappe.ui.Dialog({
      title: "Registrar assinatura",
      fields: [
        { fieldname: "signed_contract_pdf", label: "Contrato assinado (PDF)", fieldtype: "Attach", reqd: 1 },
        { fieldname: "signed_on", label: "Data real da assinatura", fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
      ],
      primary_action_label: "Confirmar assinatura",
      primary_action: async (values) => {
        dialog.disable_primary_action();
        try {
          await call(`${API.commercial}.mark_signed`, { contract: frm.doc.name, ...values });
          dialog.hide();
          await frm.reload_doc();
        } finally { dialog.enable_primary_action(); }
      },
    });
    dialog.show();
  }

  async function receiptDialog(frm) {
    const context = await call(`${API.financial}.receipt_context`, { contract: frm.doc.name });
    const dialog = new frappe.ui.Dialog({
      title: "Registrar recebimento da entrada",
      fields: [
        { fieldname: "summary", fieldtype: "HTML", options: `<div class="asa-dialog-summary">Previsto: <b>${money(context.expected)}</b> · Recebido: <b>${money(context.received)}</b> · Falta: <b>${money(context.balance)}</b></div>` },
        { fieldname: "amount", label: "Valor recebido", fieldtype: "Currency", reqd: 1, default: context.balance },
        { fieldname: "posting_date", label: "Data", fieldtype: "Date", reqd: 1, default: context.posting_date },
        { fieldname: "mode_of_payment", label: "Forma de pagamento", fieldtype: "Select", reqd: 1, options: context.payment_methods.join("\n"), default: context.payment_methods[0] },
        { fieldname: "reference_no", label: "Referência", fieldtype: "Data", description: "Use o comprovante ou identificador do PIX para impedir duplicidades." },
      ],
      primary_action_label: "Registrar recebimento",
      primary_action: async (values) => {
        dialog.disable_primary_action();
        try {
          await call(`${API.financial}.register_receipt`, { contract: frm.doc.name, ...values });
          dialog.hide();
          await frm.reload_doc();
        } finally { dialog.enable_primary_action(); }
      },
    });
    dialog.show();
  }
})();
