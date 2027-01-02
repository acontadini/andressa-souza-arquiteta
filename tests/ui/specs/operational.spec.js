const { test, expect } = require('@playwright/test');

const EMAIL = process.env.OPERATOR_EMAIL;
const PASSWORD = process.env.OPERATOR_PASSWORD;

async function login(page) {
  const response = await page.request.post('/api/method/login', { form: { usr: EMAIL, pwd: PASSWORD } });
  expect(response.ok()).toBeTruthy();
}

test.beforeEach(async ({ page }) => { await login(page); });

test('Desk e Home carregam com menu estritamente operacional', async ({ page }) => {
  const fatal = [];
  page.on('pageerror', error => fatal.push(String(error)));
  await page.goto('/app/andressa-inicio', { waitUntil: 'networkidle' });
  await expect(page.locator('.asa-shell')).toBeVisible();
  await expect(page.getByText('ANDRESSA SOUZA', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Seu escritório, em ordem.' })).toBeVisible();
  const sidebar = page.locator('.asa-sidebar');
  for (const label of ['Contatos','Propostas','Contratos','Clientes','Projetos','Tarefas','Agenda','Recebimentos','Contas a pagar','Banco de conteúdo','Publicações']) {
    await expect(sidebar.getByText(label, { exact: true })).toHaveCount(1);
  }
  for (const legacy of ['Receitas','Despesas','Contas','Andressa Studio']) {
    await expect(sidebar.getByText(legacy, { exact: true })).toHaveCount(0);
  }
  expect(fatal).toEqual([]);
});

test('Painel do dia abre com as seções do dia', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto('/app/andressa-painel-dia', { waitUntil: 'networkidle' });
  await expect(page.locator('.asa-shell')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Painel do dia', exact: true }).last()).toBeVisible();
  for (const title of ['Hoje', 'Próximos 7 dias', 'Propostas aguardando aceite', 'Projetos ativos', 'Este mês', 'Contatos pendentes']) {
    await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible();
  }
  expect(errors).toEqual([]);
});

test('Recebimentos abre e explica lembrete assistido', async ({ page }) => {
  await page.goto('/app/andressa-recebimentos', { waitUntil: 'networkidle' });
  await expect(page.getByRole('heading', { name: 'Recebimentos', exact: true }).last()).toBeVisible();
  await expect(page.getByText(/só são enviados quando você clica/i)).toBeVisible();
  await expect(page.locator('th').filter({ hasText: 'Previsto' })).toBeVisible();
  await expect(page.locator('th').filter({ hasText: 'Falta' })).toBeVisible();
});

test('Telas centrais abrem sem erro fatal', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  for (const route of ['/app/contato-andressa','/app/proposta-andressa','/app/contrato-andressa','/app/conta-a-pagar-andressa','/app/banco-de-conteudo','/app/publicacao-andressa']) {
    await page.goto(route, { waitUntil: 'networkidle' });
    await expect(page.locator('body')).not.toContainText('Internal Server Error');
    await expect(page.locator('body')).not.toContainText('Page Missing');
  }
  expect(errors).toEqual([]);
});

test('Layout permanece utilizável em viewport móvel', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/app/andressa-inicio', { waitUntil: 'networkidle' });
  await expect(page.locator('.asa-brand')).toBeVisible();
  await expect(page.getByText('Novo contato', { exact: true }).first()).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(2);
});

test('Navegação contextual pelas áreas operacionais', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/app/andressa-inicio', { waitUntil: 'networkidle' });
  await expect(page.locator('.asa-shell')).toBeVisible();
  const logo = page.locator('.asa-brand img');
  await expect(logo).toHaveAttribute('src', /andressa-logo\.svg/);

  for (const [route, title] of [['/app/contato-andressa','Contatos'], ['/app/proposta-andressa','Propostas']]) {
    await page.goto(route, { waitUntil: 'networkidle' });
    await expect(page.locator('.asa-context-nav')).toBeVisible();
    await expect(page.locator('.asa-context-nav').getByRole('link', { name: 'Início' })).toBeVisible();
    await expect(page.locator('.asa-context-nav')).toContainText(title);
    await expect(page.locator('.asa-context-links')).toContainText('Comercial');
    await page.locator('.asa-context-nav').getByRole('link', { name: 'Início' }).click();
    await expect(page).toHaveURL(/andressa-inicio/);
  }
  await page.goto('/app/andressa-inicio', { waitUntil: 'networkidle' });
  await page.locator('.asa-sidebar').getByRole('link', { name: 'Recebimentos' }).click();
  await expect(page.getByRole('heading', { name: 'Recebimentos', exact: true }).last()).toBeVisible();
  await page.locator('.asa-sidebar').getByRole('link', { name: 'Início' }).click();
  await expect(page).toHaveURL(/andressa-inicio/);

  expect(errors).toEqual([]);
});

test('Criar proposta salva rascunho vazio e reutiliza a proposta', async ({ page }) => {
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  // O teste não usa o contato real ASA-CONT-2026-00001: a proposta dele já
  // tem valor preenchido (R$ 60.000,00) e "Criar proposta" reutiliza o
  // rascunho existente. Criamos um contato só para o teste, para que a
  // proposta criada seja um rascunho novo e vazio.
  // O contato é criado pela API (frappe.client.insert): o save pelo
  // formulário travava sem resolver nem rejeitar (diagnóstico da 1.2.8:
  // a promise de cur_frm.save() ficou 'pending' por 30s), e a criação
  // do contato é só o preparo do teste — o que o teste verifica é o
  // fluxo da proposta.
  await page.goto('/app/andressa-inicio', { waitUntil: 'networkidle' });
  await page.waitForFunction(() => window.frappe && window.frappe.call);
  const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '');
  const testContactName = await page.evaluate(async (contactName) => {
    const response = await frappe.call({
      method: 'frappe.client.insert',
      args: { doc: { doctype: 'Contato Andressa', contact_name: contactName, whatsapp: '27999990000' } },
    });
    return response.message.name;
  }, `Teste Automatizado ${stamp}`);
  console.log('ASA-DIAGNOSTICO contato teste criado:', testContactName);
  await page.goto(`/app/contato-andressa/${testContactName}`, { waitUntil: 'networkidle' });
  await expect(page.locator('[data-fieldname="contact_name"] input')).toHaveValue(`Teste Automatizado ${stamp}`);
  const originalContactStatus = await page.evaluate(() => cur_frm.doc.status);
  await page.getByRole('button', { name: 'Criar proposta' }).click({ timeout: 15000 });
  await expect(page).toHaveURL(/proposta-andressa/);
  await expect(page.locator('[data-fieldname="contact"] input')).toHaveValue(testContactName);
  await expect.poll(() => page.evaluate(() => cur_frm.doc.status)).toBe('Rascunho');
  await expect(page.locator('.asa-contact-summary')).toBeVisible();
  // Seletor independente de idioma: o rótulo pode estar "Save" ou "Salvar"
  // conforme a tradução client-side já tenha rodado ou não.
  await expect(page.getByRole('button', { name: /Salvar|Save/ })).toBeVisible();
  const proposalName = await page.evaluate(() => cur_frm.doc.name);
  await expect(page.locator('[data-fieldname="total_amount"] input')).toHaveValue(/^(|0(\.00)?)$/);
  await expect(page.locator('[data-fieldname="total_amount"] input')).toBeEnabled();
  await expect(page.locator('[data-fieldname="installments"] input')).toBeEnabled();
  const requestedServices = [
    'Levantamento e briefing', 'Estudo preliminar', 'Projeto arquitetônico',
    'Imagens em 3D de fachada externa', 'Imagens em 3D dos ambientes selecionados',
    'Pontos elétricos', 'Pontos hidráulicos', 'Projeto hidrossanitário',
    'Escolha de pisos e revestimentos',
    'Escolha de texturas e tecidos: cortinas, papel de parede, tapetes etc.',
    'Projeto executivo de marcenaria', 'Detalhamento e entrega',
  ];
  expect(await page.evaluate(() => cur_frm.doc.scope.map(row => row.item_name))).toEqual(requestedServices);
  const firstServiceCheck = page.locator('.asa-scope-picker input[type="checkbox"]').first();
  await expect(firstServiceCheck).toBeVisible();
  await firstServiceCheck.check();
  await expect.poll(() => page.evaluate(() => cur_frm.doc.scope[0].included)).toBe(1);
  await firstServiceCheck.uncheck();
  await expect.poll(() => page.evaluate(() => cur_frm.doc.scope[0].included)).toBe(0);
  // Testamos os controles sem salvar valores comerciais de ensaio.
  const totalInput = page.locator('[data-fieldname="total_amount"] input');
  const installmentsInput = page.locator('[data-fieldname="installments"] input');
  await totalInput.fill('12345');
  await totalInput.press('Tab');
  await expect.poll(() => page.evaluate(() => Number(cur_frm.doc.total_amount))).toBe(12345);
  await installmentsInput.fill('3');
  await installmentsInput.press('Tab');
  await expect.poll(() => page.evaluate(() => Number(cur_frm.doc.installments))).toBe(3);
  await totalInput.fill('0');
  await installmentsInput.fill('1');
  const overlappingPairs = await page.evaluate(() => {
    const label = el => {
      const named = el.closest('[data-fieldname]');
      if (named) return named.dataset.fieldname;
      return (el.className && String(el.className).split(' ').find(c => c && c !== 'frappe-control')) || 'sem-nome';
    };
    const boxes = [...document.querySelectorAll('.form-layout .frappe-control')].filter(el => el.offsetWidth && el.offsetHeight && !el.parentElement.closest('.frappe-control')).map(el => ({ name: label(el), rect: el.getBoundingClientRect() }));
    const pairs = [];
    boxes.forEach((a, i) => {
      boxes.slice(i + 1).forEach(b => {
        const overlapX = Math.min(a.rect.right, b.rect.right) - Math.max(a.rect.left, b.rect.left);
        const overlapY = Math.min(a.rect.bottom, b.rect.bottom) - Math.max(a.rect.top, b.rect.top);
        if (overlapX > 4 && overlapY > 4) pairs.push(`${a.name} x ${b.name} (sobreposicao ${Math.round(overlapX)}x${Math.round(overlapY)}px)`);
      });
    });
    return pairs;
  });
  console.log('ASA-DIAGNOSTICO sobreposicoes:', JSON.stringify(overlappingPairs));
  expect(overlappingPairs).toEqual([]);
  const pdfResponsePromise = page.context().waitForEvent('response', response => response.url().includes('/api/method/frappe.utils.print_format.download_pdf'));
  await page.getByRole('button', { name: 'Gerar prévia do PDF' }).click();
  const pdfResponse = await pdfResponsePromise;
  expect(pdfResponse.status()).toBe(200);
  expect(pdfResponse.headers()['content-type']).toContain('application/pdf');
  const sendResult = await page.evaluate(async (name) => {
    try {
      await frappe.call({ method: 'andressa_studio.api.commercial.mark_proposal_sent', args: { proposal: name } });
      return 'sent';
    } catch (error) { return String(error); }
  }, proposalName);
  expect(sendResult).not.toBe('sent');
  await expect.poll(() => page.evaluate(() => cur_frm.doc.status)).toBe('Rascunho');

  await page.goto(`/app/contato-andressa/${testContactName}`, { waitUntil: 'networkidle' });
  await expect.poll(() => page.evaluate(() => cur_frm.doc.status)).toBe(originalContactStatus);
  await page.getByRole('button', { name: 'Criar proposta' }).click();
  await expect(page).toHaveURL(new RegExp(proposalName));
  expect(errors).toEqual([]);
});
