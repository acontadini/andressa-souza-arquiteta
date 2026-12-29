# Consolidação 1.2.10 — Aceite da proposta pelo WhatsApp e proposta enviada congelada

## Problema (relatado pelo Andrey em 2026-12-15)

O fluxo da proposta não estava 100% funcional: dava para gerar vários PDFs da
mesma proposta e, ao clicar em aprovar no PDF, o link de aceite estava
indisponível. O Andrey também observou que o sistema local não ficará no ar
24/7 e pediu indicação de hospedagem gratuita.

## Diagnóstico (confirmado no código)

- O `compose.yaml` (configurator) fixa `public_site_url=http://localhost:8091`
  a cada instalação local. O botão "Aceitar proposta" do PDF e o texto de
  envio pelo WhatsApp eram montados dessa URL. No celular do cliente,
  `localhost` é o próprio aparelho: o link já nascia quebrado para qualquer
  pessoa fora da máquina do Andrey.
- O botão "Gerar PDF" aparecia em qualquer status, sem limite.
- Depois de Enviada, a proposta continuava editável: valor, escopo e parcelas
  podiam mudar e gerar outro PDF com o mesmo número e o mesmo token.
- O aceite online só funciona com status Enviada, mas o PDF completo em
  rascunho já saía com botão de aceitar.

## Decisão

Aceite pelo WhatsApp agora, sem hospedagem. Opções avaliadas: Oracle Cloud
Always Free (2 OCPU/12 GB ARM em 2026, 24/7 de verdade, pede cartão e a
capacidade na região de São Paulo é disputada), Cloudflare Tunnel gratuito a
partir do PC (só funciona com o PC ligado) e Frappe Cloud a partir de
US$ 10/mês. A página de aceite online continua no sistema para o dia em que
houver URL pública.

## O que mudou

- `domain.py`: `is_public_site_url` (localhost, IP privado/loopback e
  domínios `.local`/`.localhost`/`.internal` não são públicos),
  `acceptance_code` (6 caracteres derivados do token) e
  `whatsapp_acceptance_message`.
- `proposal_print.py` + template: botão principal "Aceitar pelo WhatsApp"
  com mensagem pronta (número, valor, código de conferência); secundário
  "Tirar dúvida pelo WhatsApp"; "Aceitar online" só com URL pública de
  verdade; prévia incompleta identificada e sem botão de aceite.
- `api/commercial.py`: texto de envio ao cliente sem link quebrado,
  orientando o aceite pelo botão do PDF ou respondendo ACEITO com o código;
  `proposal_context` devolve `acceptance_url` nulo sem URL pública e o
  `acceptance_code`; link público só abre proposta Enviada/Aceita/Contrato
  preparado; novo `create_revision`.
- Controller da proposta: depois de enviada, campos comerciais, escopo e
  parcelas congelam (`PROTECTED_AFTER_SENT`/`frozen_changes`), inclusive
  contra a sincronização automática de parcelas e o pré-preenchimento de
  briefing. Status, aceite e contrato seguem livres.
- Tela (`andressa_app.js`): botões por estado — "Gerar prévia do PDF"
  (rascunho incompleto), "Baixar PDF e marcar como enviada" (rascunho
  completo; abre o WhatsApp do cliente e o PDF baixado é anexado
  manualmente), "Baixar PDF enviado", "Registrar aceite", "Preparar
  contrato" e "Criar revisão". Proposta congelada abre com campos somente
  leitura e escopo desabilitado, com o código de conferência no aviso.
- Teste de tela: clique em "Gerar prévia do PDF" no lugar de "Gerar PDF",
  mesma verificação.
- Novos testes locais em `tests/test_proposal_flow.py`.
- Correção do "Preparar contrato" (furo pré-existente revelado no teste
  manual): contato ganha dados de contrato opcionais (CPF, endereço, número,
  complemento, bairro, UF, CEP) e o contrato nasce com eles; rascunho de
  contrato pode ficar incompleto, a exigência de CPF/endereço/número/cidade
  passa para a geração do PDF com mensagem em português, e a tela do
  contrato avisa o que falta. Antes, o botão quebrava sempre: o contrato
  exigia dados que o contato nem tinha como guardar.

- PDF final anexado na proposta ao enviar (pedido do Andrey): arquivo
  privado `Proposta-ASA-PROP-....pdf`, gerado uma única vez no servidor;
  "Baixar PDF enviado" abre o anexo. Propostas anteriores ganham o anexo ao
  registrar o aceite ou no primeiro clique em baixar.
- Correção do erro ao abrir o contrato (pré-existente): `contract_context`
  comparava data com texto e quebrava com `TypeError` quando o contrato
  tinha parcelas; corrigido e auditado como caso único.

- Contrato completo a partir do modelo da Andressa: template próprio com as
  oito cláusulas, dados da proposta aprovada e padrões editáveis em
  Integrações Andressa (multa, revisões, visitas, rescisão, vigência, foro e
  identificação da contratada). O texto final deve ser revisado pela Andressa
  antes de uso com cliente, principalmente multa e rescisão.

- Revisão de código com as skills de Frappe: APIs com methods, type hints e
  permissão explícita; token do aceite público validado como texto; sem
  commit no meio do recebimento; leitura de recebíveis sem escrita; templates
  escapando texto; lembretes em R$ brasileiro.

- Contrato com a identidade visual da proposta: capa escura com logo, cards
  das partes e do valor, cláusulas em faixa escura e assinaturas em card.

## Validação

- Suíte local completa: 42/43. A única falha é a pré-existente de
  `tests/test_v111.py` (template de 9 páginas esperado, hoje 10), já presente
  na main e fora do escopo.
- Template do PDF renderizado localmente nos cenários final (botão de
  WhatsApp com código, sem aceite online) e prévia (sem botão de aceite).
- JS validado com `node --check`; Python compilado.
- Não validado daqui: instalação, clique a clique na tela, congelamento e
  revisão contra o banco real — isso só a instalação na máquina do Andrey
  confirma (smoke 1.2.10, 7/7 testes de tela).

## Instalação

Backup antes, `CUSTOM_TAG=1.2.10` no `.env` da pasta de instalação,
`git fetch` + checkout da branch, `.\install.ps1` a partir da pasta
`andressa-github`. Roteiro de teste manual: proposta completa em rascunho →
"Baixar PDF e marcar como enviada" → conferir PDF (botão Aceitar pelo
WhatsApp com código, nenhum link localhost) → tentar editar valor (deve
estar somente leitura) → "Criar revisão" abre rascunho editável novo →
"Registrar aceite" na enviada → "Preparar contrato".
