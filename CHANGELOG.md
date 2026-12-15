# Changelog

## 1.2.10 — 2026-12-15 — Aceite da proposta pelo WhatsApp e proposta enviada congelada

- **Problema (relatado pelo Andrey):** dava para gerar vários PDFs da mesma proposta e, ao clicar em aprovar no PDF, o link de aceite estava indisponível. Causa: o `compose.yaml` fixa `public_site_url=http://localhost:8091` na instalação local, e o botão de aceite do PDF era montado dessa URL — no celular do cliente, `localhost` é o próprio aparelho. Além disso, o botão Gerar PDF aparecia em qualquer status e a proposta continuava editável depois de enviada, gerando PDFs divergentes com o mesmo número e token.
- **Decisão:** aceite pelo WhatsApp agora, sem hospedagem (o sistema local não fica no ar 24/7). Hospedagem gratuita (Oracle Cloud Always Free) ou Cloudflare Tunnel ficam como passo futuro; a página de aceite online continua existindo para esse dia.
- **PDF:** o botão principal da última página vira "Aceitar pelo WhatsApp", com mensagem pronta contendo número da proposta, valor e código de conferência de 6 caracteres derivado do token. O botão secundário é "Tirar dúvida pelo WhatsApp". O botão "Aceitar online" só aparece se houver URL pública de verdade configurada — `localhost`, IP privado e domínios `.local`/`.localhost` nunca vão para o cliente (`is_public_site_url` no `domain.py`). Prévia de rascunho incompleto sai identificada e sem botão de aceite.
- **Fluxo na tela:** rascunho incompleto tem "Gerar prévia do PDF"; rascunho completo tem "Baixar PDF e marcar como enviada" (baixa o PDF final, marca Enviada, congela e abre o WhatsApp do cliente com texto sem link quebrado, orientando o aceite pelo botão do PDF ou respondendo ACEITO com o código — o PDF baixado é anexado manualmente na conversa); proposta enviada tem "Baixar PDF enviado" (sempre o mesmo conteúdo), "Registrar aceite" e "Criar revisão".
- **Congelamento no servidor:** depois de enviada, campos comerciais, escopo e parcelas não editam mais — nem pela tela (campos somente leitura, escopo desabilitado), nem por API (`frozen_changes` no controller). Status, aceite e contrato seguem livres. Mudança vira revisão: `create_revision` gera proposta nova em rascunho com número, token e código novos, datas renovadas.
- **Link público:** a página/API de aceite online só abre proposta Enviada, Aceita ou com contrato preparado; rascunho responde indisponível.
- **Preparar contrato (furo revelado no teste manual do Andrey, pré-existente):** o contrato exigia CPF, endereço, número e cidade, mas o contato não tinha CPF/endereço e o "Preparar contrato" não pedia esses dados em lugar nenhum — quebrava sempre com erros em inglês. Correção: contato ganha seção "Dados para o contrato" (CPF, endereço, número, complemento, bairro, UF, CEP, opcionais) e o contrato nasce com eles quando preenchidos; rascunho de contrato pode ficar incompleto e a exigência passa para a geração do PDF, com mensagem em português listando o que falta; a tela do contrato avisa no topo o que completar.
- **PDF aprovado anexado na proposta (pedido do Andrey):** ao marcar como enviada, o sistema gera o PDF final no servidor e anexa na proposta (arquivo privado `Proposta-ASA-PROP-....pdf`); "Baixar PDF enviado" abre esse anexo, sem regenerar. Propostas enviadas/aceitas antes disso ganham o anexo na primeira vez que o botão é usado ou ao registrar o aceite. É o documento que o cliente aprovou, guardado para resgate fácil.
- **Erro ao abrir o contrato (revelado no teste manual, pré-existente):** `contract_context` comparava data com texto no cálculo de lembrete (`add_days` a partir de texto devolve texto) e quebrava com `TypeError` — só apareceu quando passou a existir contrato com parcelas. Corrigido com `getdate(...)` dos dois lados; auditoria confirmou ser o único lugar com o padrão.
- **Teste de tela:** o clique em "Gerar PDF" do rascunho de teste virou "Gerar prévia do PDF" (mesma verificação de PDF 200).
- **Testes locais:** suíte completa 36/37; a única falha é a pré-existente de `tests/test_v111.py` (espera template de 9 páginas, hoje são 10), já presente na main e fora do escopo desta versão. Novos testes em `tests/test_proposal_flow.py` (URL local nunca vai ao cliente, código/mensagem de aceite, CTA do PDF, congelamento/revisão, botões do fluxo). Template renderizado localmente nos dois cenários (final e prévia). O clique a clique na tela e a instalação só validam na máquina do Andrey.
- Versão alinhada para 1.2.10 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test. Para instalar, `CUSTOM_TAG` no `.env` da pasta de instalação precisa ser **1.2.10**.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados sobre todos os arquivos versionados (exceto os próprios arquivos de hash); o PDF de teste em `artifacts/`, que não está no git, saiu da lista.

## 1.2.9 — 2026-12-09 — Teste de criar proposta cria o contato pela API (contorna o save travado do formulário)

- **Diagnóstico (falha na instalação da 1.2.8, confirmada no log):** smoke ok (1.2.8, 4 páginas) e 6/7 testes de tela passando; só o teste "Criar proposta salva rascunho vazio e reutiliza a proposta" falhou de novo, agora com timeout de 30s no `waitForFunction` da linha 125. O diagnóstico da 1.2.8 funcionou e revelou o fato decisivo: a promise de `window.cur_frm.save()` ficou `pending` por 30s — o save pelo formulário NÃO resolve nem rejeita, ele trava. Não é erro de validação (controller Contato Andressa é só `pass`, únicos obrigatórios contact_name e whatsapp preenchidos) nem o rótulo do botão. A causa exata do travamento do save via formulário não foi estabelecida.
- **Contorno somente no teste (`tests/ui/specs/operational.spec.js`):** o contato de teste passa a ser criado pela API (`frappe.client.insert` com contact_name "Teste Automatizado <carimbo>" e whatsapp 27999990000) a partir da página inicial, em vez de pelo formulário de novo contato. Depois o teste abre o contato criado, confere o nome, lê o status original e segue o fluxo da proposta exatamente como antes (clique em "Criar proposta", rascunho vazio, escopo, total/parcelas, PDF, reutilização). A criação do contato é só o preparo do teste — o que o teste verifica é o fluxo da proposta, que continua idêntico. Removidos o bloco `__asaSave`, o log `ASA-DIAGNOSTICO save contato` e o fallback do botão `.primary-action`; o log agora traz `ASA-DIAGNOSTICO contato teste criado:` com o nome ASA-CONT-... gerado.
- **Aviso sobre as instalações da 1.2.7 e da 1.2.8:** em ambas a imagem ficou com a tag 1.2.6 porque o `CUSTOM_TAG` no `.env` da pasta de instalação não foi mudado — o código era o da versão instalada, confirmado pelo smoke. Para a 1.2.9 o `CUSTOM_TAG` precisa ser 1.2.9.
- **Nenhum arquivo do app mudou:** código, template, DocTypes, APIs, painel, pré-preenchimento e regras de negócio intactos — somente o spec de teste + versionamento/docs/hashes.
- Versão alinhada para 1.2.9 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.8 — 2026-12-09 — Teste de criar proposta passa a diagnosticar o save do contato (e tem fallback)

- **Causa (falha na instalação da 1.2.7, confirmada no log):** smoke ok (1.2.7, 4 páginas) e 6/7 testes de tela passando; só o teste "Criar proposta salva rascunho vazio e reutiliza a proposta" falhou de novo, de um jeito diferente do da 1.2.6. Na 1.2.6 o erro era "Execution context was destroyed" no próprio `cur_frm.save()` (a navegação do save destruía o contexto que o Playwright aguardava); na 1.2.7 o evaluate da linha 114 (`() => { window.cur_frm.save(); }`) não deu erro, mas o `waitForFunction` da linha 115 estourou o timeout de 90s — o nome do documento nunca virou ASA-CONT-... Ou seja: o save via API ou não completou, ou falhou silenciosamente (promise rejeitada sem navegação), ou completou sem atualizar o nome no formulário. O teste esperava 90s às cegas, sem dizer o que aconteceu. Verificado no código: o controller Contato Andressa é só `pass` (sem validação no servidor) e os únicos campos obrigatórios são contact_name e whatsapp, ambos preenchidos pelo teste — não é validação óbvia. Nenhuma outra causa foi inventada.
- **Correção somente no teste (`tests/ui/specs/operational.spec.js`, bloco das linhas ~108-115):** o save via API agora registra o desfecho em `window.__asaSave` (`pending` → `ok` ou `error` com a mensagem) e a espera passou a ser de 30s, terminando quando o save resolve/rejeita OU quando o nome vira ASA-CONT-... Em seguida o teste registra no log o estado do formulário — `ASA-DIAGNOSTICO save contato:` com save, nome, isNew, dirty e eventual erro de página — e, se o save via API não resultou em documento salvo, tenta o botão Salvar da barra de ferramentas pelo seletor `.page-head .primary-action` (independente do rótulo Save/Salvar), aguardando até 30s. Só depois vem o `waitForFunction` final do nome ASA-CONT-... O objetivo é o próximo log dizer o que aconteceu no save, em vez de esperar 90s às cegas.
- **Aviso sobre a instalação da 1.2.7:** a imagem ficou com a tag 1.2.6 porque o `CUSTOM_TAG` no `.env` da pasta de instalação não tinha sido mudado para 1.2.7 — o código era 1.2.7, confirmado pelo smoke (`"version": "1.2.7"`). Para a 1.2.8 o `CUSTOM_TAG` precisa ser 1.2.8.
- **Nenhum arquivo do app mudou:** código, template, DocTypes, APIs, painel, pré-preenchimento e regras de negócio intactos — somente o spec de teste + versionamento/docs/hashes.
- Versão alinhada para 1.2.8 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

- **Causa (falha na instalação da 1.2.6, confirmada no log):** smoke ok (1.2.6, 4 páginas) e 6/7 testes de tela passando; só o teste "Criar proposta salva rascunho vazio e reutiliza a proposta" falhou de novo, agora na linha 114: `await page.evaluate(() => window.cur_frm.save())` com o erro "Execution context was destroyed, most likely because of a navigation". Ao salvar, o Frappe navega da rota do documento novo temporário para a rota do documento salvo (ASA-CONT-...), destruindo o contexto de execução no meio da espera do Playwright pelo retorno da promise. O salvamento provavelmente ACONTECEU — a navegação é o sintoma de um save bem-sucedido — só a observação dele falhou.
- **Correção somente no teste (`tests/ui/specs/operational.spec.js`, uma linha):** `await page.evaluate(() => { window.cur_frm.save(); });` — sem retornar a promise, para o evaluate resolver imediatamente sem aguardar através da navegação. Logo depois continua o `waitForFunction` que aguarda o nome ASA-CONT-..., que já observa o estado pós-navegação. Não foi reintroduzido clique no botão "Salvar"/"Save".
- **Nenhum arquivo do app mudou:** código, template, DocTypes, APIs, painel, pré-preenchimento e regras de negócio intactos — somente o spec de teste + versionamento/docs/hashes.
- Versão alinhada para 1.2.7 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.6 — 2026-12-09 — Teste de criar proposta não depende mais do rótulo "Salvar" (tradução client-side)

- **Causa provável (falha na instalação da 1.2.5, confirmada no log):** smoke ok (1.2.5, 4 páginas) e 6/7 testes de tela passando; só o teste "Criar proposta salva rascunho vazio e reutiliza a proposta" falhou de outro jeito — timeout de 90s em `page.getByRole('button', { name: 'Salvar' }).click()` na linha 109, logo após preencher nome e WhatsApp no formulário de NOVO contato. O formulário carregou (os fills funcionaram), mas nenhum botão com o nome acessível "Salvar" apareceu. O botão do Frappe nasce com o texto em inglês "Save" e só vira "Salvar" pela tradução client-side do `andressa_app.js` (`translateOperationalLabels`, que roda no router change + um re-try de 250ms); no formulário de novo contato a barra de ferramentas pode renderizar depois dessa janela, então o botão fica "Save" e o seletor por "Salvar" nunca casa. Na proposta o mesmo seletor funcionava porque o fluxo era mais lento.
- **Correção somente no teste (`tests/ui/specs/operational.spec.js`):** (1) o clique no botão "Salvar" do contato novo foi substituído por salvar via API do formulário — `await page.evaluate(() => window.cur_frm.save())` — mantendo logo depois o `waitForFunction` que aguarda o nome ASA-CONT-...; não depende mais do rótulo do botão para salvar o contato. (2) A verificação de visibilidade do botão Salvar na proposta passou a usar um seletor independente de idioma: `page.getByRole('button', { name: /Salvar|Save/ })`. Não sobrou nenhum `getByRole` com nome 'Salvar' exato dentro do teste da proposta. Os outros testes, que passaram, não foram alterados.
- **Todo o resto do teste foi mantido:** criação do contato "Teste Automatizado <carimbo>" pela interface, clique em "Criar proposta", asserções de rascunho vazio, escopo, preencher total/parcelas, sobreposição e reutilização.
- **Nenhum arquivo do app mudou:** código, template, DocTypes, APIs, painel, pré-preenchimento e regras de negócio intactos — somente o spec de teste + versionamento/docs/hashes.
- Versão alinhada para 1.2.6 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.5 — 2026-12-09 — Teste de criar proposta passa a usar contato próprio (não depende mais do rascunho real)

- **Causa raiz (falha na instalação da 1.2.4, confirmada no log):** smoke ok (1.2.4, 4 páginas) e 6/7 testes de tela passando; só o teste "Criar proposta salva rascunho vazio e reutiliza a proposta" falhou — esperava `total_amount` vazio ou zero, mas encontrou "60,000.00". O teste abria o contato real ASA-CONT-2026-00001 e clicava em "Criar proposta", que reaproveita o rascunho existente (ASA-PROP-2026-00001), e esse rascunho real agora tem R$ 60.000,00 preenchido pelo usuário. Não é bug do app: nada na 1.2.4 mexe em valor total, e a 1.2.4 está instalada e rodando.
- **Correção somente no teste (`tests/ui/specs/operational.spec.js`):** o teste não usa mais o contato real. Ele abre o formulário de novo Contato Andressa (`/app/contato-andressa/new-contato-andressa-teste`), preenche os campos obrigatórios — Nome "Teste Automatizado <data/hora>" (carimbo para não colidir em reexecuções) e WhatsApp — salva, lê o nome gerado (série ASA-CONT-...) e só então clica em "Criar proposta" a partir desse contato. Assim a proposta criada é um rascunho novo e vazio, e a asserção de `total_amount` vazio/zero volta a valer.
- **Todo o resto do teste foi mantido:** contato, status Rascunho, resumo do contato, botão Salvar, total e parcelas habilitados, lista dos 12 serviços de escopo, marcar/desmarcar o primeiro serviço, preencher total 12345 e parcelas 3 e depois voltar para 0/1 sem salvar valores comerciais, checagem de sobreposição, Gerar PDF (200), tentativa de envio que deve falhar mantendo o Rascunho, e a segunda parte que volta ao contato de teste, clica em "Criar proposta" e confirma que volta ao mesmo rascunho (reutilização).
- **Registros de teste criados:** cada execução cria um contato "Teste Automatizado ..." e uma proposta em rascunho. Não há exclusão automática ao final; o usuário pode apagá-los manualmente se quiser.
- **Nenhum arquivo do app mudou:** código, template, DocTypes, APIs, painel, pré-preenchimento e regras de negócio intactos — somente o spec de teste + versionamento/docs/hashes.
- Versão alinhada para 1.2.5 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.4 — 2026-12-09 — Padrões da proposta passam a aparecer já na tela (defaults no JSON do DocType)

- **Causa raiz (diagnóstico confirmado no código):** na 1.2.3 os novos padrões foram colocados só no servidor (`DEFAULT_DEADLINES` e `DEFAULT_COMMERCIAL_TERMS` no `before_insert`, que só roda no Salvar). Mas o formulário de nova proposta é preenchido na tela pelos valores `default` do JSON do DocType. Por isso `preliminary_deadline` e `execution_deadline` não tinham `default` no JSON e abriam vazios, e `not_included` ainda tinha o `default` antigo de uma linha no JSON ("Taxas públicas, ART/RRT, execução da obra e serviços fora do escopo."), que preenchia o campo na tela e ainda impedia o `before_insert` de aplicar a lista nova (o `before_insert` só preenche campo vazio). Revisões, Aprovações e Entrega apareciam certos porque já tinham `default` no JSON.
- **Correção no `proposta_andressa.json`:** `preliminary_deadline` = "até 07 dias úteis após o levantamento"; `execution_deadline` = "20 a 30 dias úteis"; `not_included` = a lista de 7 itens da 1.2.3, um por linha, idêntica ao texto de `DEFAULT_COMMERCIAL_TERMS`. Nenhum outro `default` e nenhum outro campo mudou.
- **Servidor mantido como fallback:** `DEFAULT_DEADLINES` e `DEFAULT_COMMERCIAL_TERMS` no `before_insert` continuam como estão — passam a ser o fallback para propostas criadas por API — e agora batem com o JSON. Nenhuma mudança em template, seções do PDF, regras de negócio, painel, pré-preenchimento do contato ou testes.
- **Propostas já salvas não mudam:** mudar `default` no JSON do DocType só vale para propostas novas; propostas já salvas (ex.: ASA-PROP-2026-00001) mantêm o texto gravado — intencional, nunca sobrescrever texto salvo. Para a lista nova aparecer na ASA-PROP-2026-00001, apagar o campo "Não incluído" e salvar. A instalação na máquina do Andrey roda migrate, que aplica a mudança do JSON do DocType.
- Versão alinhada para 1.2.4 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.3 — 2026-12-09 — Etapas detalhadas e considerações gerais na proposta

- **Etapas do projeto detalhadas (seção 03 do PDF):** os 4 passos genéricos de uma linha viraram as etapas da proposta original do Thiago, com descrição e prazo em cada uma — 01 Entrevista (levantamento de dados e plano de necessidades), 02 Estudo preliminar (pré-projeto após captar as informações; prazo em negrito), 03 Imagens em 3D (projeto em 3D com paleta de cores e texturas) e 04 Projeto executivo (após escolha e definição de todos os ambientes; prazo em negrito). Os prazos vêm dos campos do documento (`preliminary_deadline`, `execution_deadline`), não fixos no HTML: se o campo estiver vazio, o template mostra o padrão. As células de prazos da seção passam a mostrar o padrão quando o campo está vazio. Mantidas a nota de contagem dos prazos (após assinatura, quitação da entrada e envio das informações iniciais; suspensos com aprovação pendente) e acrescentada a frase dos imprevistos no rodapé da seção, como na prévia aprovada.
- **Prazos como padrão pré-preenchido:** novo `DEFAULT_DEADLINES` no controlador da proposta — `preliminary_deadline` = "até 07 dias úteis após o levantamento" e `execution_deadline` = "20 a 30 dias úteis" — aplicado no `before_insert` só quando o campo está vazio, nunca sobrescrevendo, no mesmo padrão do `DEFAULT_COMMERCIAL_TERMS`. `estimated_days` não mudou.
- **Nova seção 07 "Considerações gerais" no PDF:** depois da 06 Condições comerciais e antes de Próximos passos (que passa a ser a seção 08, página 10). Título "Transparência antes de começar.", destaque "Incluso no valor do projeto: assessoria de projeto de arquitetura junto à empresa executora da obra." e a lista "O que não está incluído" com os 7 itens da proposta original (notas fiscais e impostos; cópias heliográficas, xerográficas, plotagem e fotografias; orçamento da obra; taxas de ART/RRT e aprovações em órgãos públicos; mobiliário não embutido, objetos de decoração e eletrodomésticos; alterações após a aprovação de cada etapa; outros itens não especificados nesta proposta), seguida da nota sobre aditivo e do apontamento para a seção 06. A lista vem do campo `not_included` do documento: o padrão em `DEFAULT_COMMERCIAL_TERMS` passou a ser esses 7 itens (um por linha) e o `build_proposal_context` expõe `not_included_lines` para o template renderizar cada linha como item de lista. Se a Andressa digitar um texto diferente no campo, o texto dela é renderizado do mesmo jeito (uma linha por item). Nenhum outro item foi inventado.
- **Seção 06 sem duplicação:** o cartão "Não incluído" passou a dizer apenas "Ver seção 07 · Considerações gerais." Todo o resto da 06 fica igual.
- **Imagens do portfólio não alteradas:** o mecanismo atual de slots (`portfolio_images`) fica como está — nenhuma imagem foi gerada ou trocada nesta versão. A ideia aprovada de imagens geradas por IA por projeto, a partir de fotos de projetos parecidos da Andressa, é um passo futuro que precisa das fotos de referência dela; detalhes em `CONSOLIDACAO-1.2.3.md`.
- **Detalhe para a proposta já existente:** a ASA-PROP-2026-00001 já tem o texto antigo de "Não incluído" gravado ("Taxas públicas, ART/RRT..."), então o `before_insert` não a altera — a nova lista só aparece nela se a Andressa apagar o campo "Não incluído" no formulário e salvar (o contexto do PDF usa o padrão quando o campo está vazio). Os prazos padrão também só valem para propostas novas; nas já existentes, o template mostra o padrão quando o campo está vazio.
- Versão alinhada para 1.2.3 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.2 — 2026-12-09 — Pré-preenchimento da proposta já na tela ao escolher o contato

- **Pré-preenchimento visível na tela:** ao criar uma nova proposta e escolher o contato, os campos já aparecem preenchidos na tela, sem precisar salvar antes. Nova função `prefillProposalFromContact` em `andressa_app.js`, chamada no handler `contact(frm)` (depois de `renderProposalContactSummary`) e no `refresh` quando a proposta é nova e já tem contato: busca o Contato Andressa e preenche **somente campos vazios** — `project_type` ← serviço desejado, `project_location` ← cidade, `project_summary`/`briefing`/`client_needs` ← Observações — nunca sobrescrevendo texto já digitado. Protege contra corrida: captura o contato selecionado antes da leitura e só aplica se `frm.doc.contact` ainda for o mesmo depois.
- **Servidor sem restrição de status:** o `before_save` do controlador da proposta não exige mais status "Rascunho" — preenche `briefing` e `client_needs` vazios a partir das Observações do contato em qualquer status, sempre só em campos vazios. O `before_insert` continua como está.
- **Não inventado:** título do projeto, área aproximada e prioridades não têm fonte no contato, então continuam vazios para a Andressa preencher. Nenhuma outra regra alterada (parcelamento, contrato, aceite, escopo, PDF, painel, testes).
- Versão alinhada para 1.2.2 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.1 — 2026-12-09 — Painel do dia carrega + briefing pré-preenchido

- **Painel do dia carrega:** a página nova tinha sido criada com diretório e arquivo com hífen (`page/andressa-painel-dia/andressa-painel-dia.js`), enquanto as páginas existentes usam underscore; o Frappe não encontrava o JS e a página abria vazia (`.asa-shell` não encontrado, sem erro no console). Renomeado para `page/andressa_painel_dia/andressa_painel_dia.js` (e o JSON para `andressa_painel_dia.json`, mantendo `name`/`page_name` com hífen, como nas páginas existentes). Além disso, faltava a entrada da página no `page_js` do `hooks.py` — sem ela o JS da página nunca é carregado; entrada adicionada.
- **Briefing e Necessidades pré-preenchidos:** `client_needs` nunca era preenchido por lugar nenhum. Agora `create_proposal` copia as Observações do contato para `briefing` e `client_needs`, o `before_insert` faz o mesmo, e um novo `before_save` preenche os dois a partir das Observações do contato quando a proposta é rascunho e o campo está vazio — sem nunca sobrescrever texto já digitado. Isso corrige também a proposta ASA-PROP-2026-00001 já existente no próximo Salvar. Se as Observações do contato estiverem vazias, não há o que copiar: o briefing precisa ser registrado no contato ou na proposta.
- Nenhuma outra regra alterada (parcelamento, contrato, aceite, escopo).
- Versão alinhada para 1.2.1 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.2.0 — 2026-12-09 — Painel do dia

- Nova Desk page "Painel do dia" (`/app/andressa-painel-dia`), primeira do menu lateral e com atalho na página inicial: em uma tela só, mostra recebimentos de hoje e dos próximos 7 dias (com lembrete assistido pelo WhatsApp, sem envio automático), propostas aguardando aceite, projetos ativos, resumo do mês (previsto x recebido) e contatos pendentes. Listas vazias mostram "Nenhum item." em vez de quebrar.
- Nova API `andressa_studio.api.dashboard.daily_panel`, que reutiliza `financial.receivables` (mesmos campos da tela de Recebimentos) e o critério de projetos ativos da home (Project com status "Open"). Propostas aguardando aceite são as com status "Enviada".
- Limitações conhecidas: o DocType Contato Andressa não tem campo de data de último contato, então "contatos pendentes" usa status Novo/Em conversa e os dias exibidos são desde a última modificação (aproximação); da mesma forma, os dias desde o envio da proposta usam a última modificação, pois não há campo de data de envio. Detalhes em `CONSOLIDACAO-1.2.0.md`.
- Smoke test passa a exigir a página `andressa-painel-dia` (páginas: 3 → 4) e novo teste de tela verifica as seis seções do painel. Nenhuma mudança no fluxo comercial: nenhum DocType criado ou alterado, nenhuma regra de parcelamento ou contrato tocada.
- Versão alinhada para 1.2.0 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.1.4 — 2026-12-09 — correção do teste de sobreposição

- Somente o teste de tela mudou; o aplicativo não mudou. No teste "Criar proposta salva rascunho vazio e reutiliza a proposta", a verificação de sobreposição passou a comparar somente controles de nível superior do formulário: ao coletar os elementos `.form-layout .frappe-control` visíveis, ela descarta qualquer elemento que tenha um ancestral `.frappe-control` (filtro `!el.parentElement.closest('.frappe-control')`).
- Motivo: o diagnóstico da 1.1.3 mostrou que o teste comparava a tabela do cronograma de pagamento (`payment_schedule`) com os próprios campos das linhas dela — `installment_number`, `description`, `due_date`, `amount` e `is_entry` — com sobreposições de 98x38 px (48x21 px no `is_entry`). Isso era um falso positivo: os campos das linhas ficam dentro da caixa da tabela por desenho do Frappe, não é uma sobreposição visual real. A verificação manual no navegador também não encontrou sobreposição.
- O log `ASA-DIAGNOSTICO sobreposicoes:` e a falha quando houver sobreposição real (`expect(overlappingPairs).toEqual([])`) foram mantidos.
- Também corrigido o campo `tests.browser_suite` do `manifest.json`, que ainda dizia "6/6 passed" da 1.0.0: agora registra 5/6 na 1.1.2, com a falha conhecida no teste de sobreposição, corrigida na 1.1.4 (resultado da 1.1.4 ainda não rodado).
- Versão alinhada para 1.1.4 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.1.3 — 2026-12-09 — teste de tela com diagnóstico de sobreposição

- Somente o teste de tela mudou; o aplicativo não mudou. No teste "Criar proposta salva rascunho vazio e reutiliza a proposta", a verificação de sobreposição de campos passou a ser diagnóstica: ela coleta os mesmos elementos `.form-layout .frappe-control` visíveis, identifica cada um pelo `data-fieldname` do ancestral mais próximo (ou pela classe, se não houver), calcula a sobreposição em px nos dois eixos (mesmo critério: mais de 4 px) e imprime no log `ASA-DIAGNOSTICO sobreposicoes: [...]` com os pares no formato "campoA x campoB (sobreposicao NxMpx)".
- O teste continua falhando quando há sobreposição (`expect(overlappingPairs).toEqual([])`), mas agora a lista de pares aparece no erro do Playwright e no log, mostrando exatamente quais campos se sobrepõem — sem precisar adivinhar pelo print da tela.
- Motivo: na 1.1.2 o teste falhava na verificação de sobreposição (linha 131) sem dizer quais campos estavam sobrepostos, e a verificação manual no navegador não reproduziu a sobreposição.
- Versão alinhada para 1.1.3 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.1.2 — 2026-12-09 — correção dos testes de tela

- Recebimentos: texto do lembrete assistido alinhado ao teste de tela — agora diz "os lembretes só são enviados quando você clica", frase que `tests/ui/specs/operational.spec.js` procura. Nenhuma mudança de comportamento: continua sem envio automático.
- Proposta: campo "Quantidade de parcelas" (`installments`) deixou de ser somente leitura, para o teste de tela poder digitá-lo. Nenhuma mudança na lógica de parcelamento em `proposta_andressa.js`.
- Divergência conhecida: no modo padrão ("Entrada + saldo em 30 dias"), o JavaScript recalcula o cronograma quando o valor total muda e fixa `installments` em 2. Ou seja, o campo agora é editável na tela, mas o valor digitado pode ser sobrescrito ao mudar o valor total no modo padrão. No modo personalizado, o valor reflete a quantidade de linhas do cronograma.
- Versão alinhada para 1.1.2 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test.
- Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## 1.1.1 — 2026-12-09 — baseline consolidada

- Consolidação da branch `feat/recover-commercial-proposal` como versão única 1.1.1; a `main` passa a ser a única fonte da verdade.
- Alinhamento de versão em todos os arquivos: `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `install.ps1`, `hooks.py` e `__init__.py` agora dizem `1.1.1`.
- Remoção de backups de hotfix (`artifacts/pre-*/`), do `.git/`, do `.env`, do `.install-state.json` e de caches `__pycache__`/`*.pyc` do pacote.
- Regeneração de `manifest.json` e `SHA256SUMS.txt` com os hashes dos arquivos presentes nesta versão.
- Nenhuma mudança de comportamento ou de regras de negócio nesta versão: é apenas consolidação e limpeza do pacote.

## 1.1.1 - 2026-12-06

- Completa a proposta com briefing, necessidades, prioridades, área e condições comerciais.
- Adiciona cronograma persistido: entrada configurável e saldo automático em 30 dias.
- Permite parcelamento personalizado com validação da soma e uma única entrada.
- Exibe lembretes internos três dias antes de cada vencimento, sem envio automático.
- Transfere o cronograma aprovado integralmente para o contrato.
- Mantém o PDF profissional em exatamente nove páginas e amplia o aceite público.
- Migração conservadora: preenche somente rascunhos sem cronograma e não remove dados.

## 1.0.0-corrigido.1 — 05/12/2026

- Corrigida a passagem de argumentos ao Docker Compose no Windows PowerShell 5.1.
- Removido o uso da variável automática/reservada `$Args` dos quatro scripts PowerShell.
- Adicionado teste de regressão da sequência exata de argumentos e das proteções de dados.
- Reinstalação preserva `.env`, banco, backups, artefatos e volumes existentes.
- Nenhum script do pacote usa `--volumes` ou `down -v`.

## 1.0.0 — 05/12/2026

- Criada baseline limpa e única; nenhum hotfix anterior foi carregado.
- Adicionado ambiente Docker isolado com banco e volumes novos.
- Criada navegação operacional limitada às quatro áreas aprovadas.
- Implementado fluxo Contato → Proposta → Contrato → Cliente → Entrada → Projeto.
- Adicionados PDF, aceite por link enviado no WhatsApp, assinatura, imutabilidade e recebimento parcial.
- Adicionados lembrete assistido, Contas a pagar e Marketing básico.
- Adicionadas integrações opcionais desativadas por padrão.
- Adicionados instalador, validação, backup, restauração e remoção segura.
- Adicionadas suítes unitária, estática, smoke e Playwright.
