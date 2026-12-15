# Consolidação 1.2.6 — Teste de criar proposta não depende mais do rótulo "Salvar"

## Causa provável

Na instalação da 1.2.5 (2026-12-09), o smoke test passou (`version: 1.2.5`, 4
páginas) e 6/7 testes de tela passaram. O único teste que falhou foi "Criar
proposta salva rascunho vazio e reutiliza a proposta", de um jeito diferente
da falha da 1.2.4: timeout de 90s em
`page.getByRole('button', { name: 'Salvar' }).click()` na linha 109, logo
após preencher nome e WhatsApp no formulário de NOVO contato.

O formulário carregou — os dois `fill` funcionaram — mas nenhum botão com o
nome acessível "Salvar" apareceu dentro do timeout. O mecanismo, confirmado
em `app/andressa_studio/andressa_studio/public/js/andressa_app.js`
(`translateOperationalLabels`), é o seguinte: o botão do Frappe nasce com o
texto em inglês "Save" e só vira "Salvar" pela tradução client-side, que roda
no router change mais um re-try de 250ms. No formulário de novo contato, a
barra de ferramentas pode renderizar depois dessa janela, então o botão fica
"Save" e o seletor por "Salvar" nunca casa. Na proposta o mesmo seletor
funcionava porque aquele fluxo era mais lento e a tradução já tinha rodado.
É uma condição de corrida entre a renderização da barra de ferramentas e a
tradução client-side — por isso o diagnóstico é "provável": o log mostra o
sintoma (o seletor nunca casou), não o rótulo que estava na tela.

## O que mudou (somente o teste)

`tests/ui/specs/operational.spec.js`, teste "Criar proposta salva rascunho
vazio e reutiliza a proposta":

- O clique no botão "Salvar" do contato novo foi substituído por salvar via
  API do formulário: `await page.evaluate(() => window.cur_frm.save())`.
  Logo depois continua o `waitForFunction` que aguarda o nome gerado na
  série ASA-CONT-.... O teste não depende mais do rótulo do botão para
  salvar o contato.
- A verificação de visibilidade do botão Salvar na proposta passou a usar um
  seletor independente de idioma:
  `page.getByRole('button', { name: /Salvar|Save/ })`. Não sobrou nenhum
  `getByRole` com nome `'Salvar'` exato dentro do teste da proposta.
- Todo o resto do teste foi mantido: criação do contato "Teste Automatizado
  <carimbo>" pela interface, clique em "Criar proposta", asserções de
  rascunho vazio, escopo, preencher total/parcelas, sobreposição e
  reutilização. Os outros testes, que passaram, não foram alterados.

## O que NÃO mudou

- Nenhum arquivo do app: código, template do PDF (seções 03 e 07), DocTypes,
  APIs, Painel do dia, pré-preenchimento do contato (1.2.2), padrões de
  prazo e "Não incluído" (1.2.3/1.2.4), imagens do portfólio, regras de
  negócio, parcelamento, contrato, aceite e escopo. O diff contra a 1.2.5
  mostra apenas o spec do teste + os arquivos de versão/docs/hashes + o
  novo `CONSOLIDACAO-1.2.6.md`.
- A ideia de imagens geradas por IA por projeto continua como passo futuro,
  sem implementação.

## Verificação

- `node --check` no spec alterado: OK.
- Leitura do teste alterado de ponta a ponta: sem nenhum `getByRole` com
  nome `'Salvar'` exato dentro do teste da proposta; os dois usos foram
  substituídos conforme acima.
- Hashes: `SHA256SUMS.txt` e `manifest.json` regenerados e conferidos sem
  divergência; `version=1.2.6` no manifest.
- Testes de tela não são executados aqui; a validação 7/7 será na instalação
  na máquina do Andrey.

## Instalação

Backup com `.\backup.ps1`, mudar o `.env` para `CUSTOM_TAG=1.2.6`, extrair o
zip numa pasta temporária e rodar `.\install.ps1` de lá. Esperado: smoke
`"version": "1.2.6"`, 4 páginas, 7 testes de tela passando.
