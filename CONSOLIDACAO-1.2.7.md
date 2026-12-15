# Consolidação 1.2.7 — Teste de criar proposta não aguarda mais a promise do save através da navegação

## Causa

Na instalação da 1.2.6 (2026-12-09), o smoke test passou (`version: 1.2.6`, 4
páginas) e 6/7 testes de tela passaram. O único teste que falhou foi "Criar
proposta salva rascunho vazio e reutiliza a proposta", de um jeito diferente
das falhas da 1.2.4 e da 1.2.5: erro em
`await page.evaluate(() => window.cur_frm.save())`, na linha 114 do spec:

> `page.evaluate: Execution context was destroyed, most likely because of a navigation.`

O mecanismo é o seguinte: `cur_frm.save()` retorna uma promise, e o
Playwright aguarda essa promise dentro do `evaluate`. Ao salvar, o Frappe
navega da rota do documento novo temporário
(`/app/contato-andressa/new-contato-andressa-teste`) para a rota do documento
salvo (`/app/contato-andressa/ASA-CONT-...`), destruindo o contexto de
execução no meio da espera — e o `evaluate` rejeita.

O salvamento provavelmente ACONTECEU: a navegação é o sintoma de um save
bem-sucedido, não de um save falhado. O que falhou foi só a observação do
save pelo teste. Por isso o diagnóstico é "provável": o log mostra o sintoma
(a destruição do contexto durante a navegação), não uma confirmação direta de
que o documento foi persistido — essa confirmação virá do `waitForFunction`
seguinte, que aguarda o nome gerado na série ASA-CONT-... no estado
pós-navegação.

## O que mudou (somente o teste, uma linha)

`tests/ui/specs/operational.spec.js`, teste "Criar proposta salva rascunho
vazio e reutiliza a proposta":

- Antes:
  `await page.evaluate(() => window.cur_frm.save());`
- Depois:
  `await page.evaluate(() => { window.cur_frm.save(); });`

Sem retornar a promise, o `evaluate` resolve imediatamente, sem aguardar
através da navegação. Logo depois continua o `waitForFunction` que aguarda
`window.cur_frm && cur_frm.doc && /^ASA-CONT-/.test(cur_frm.doc.name)` — ele
já observa o estado pós-navegação. Não foi reintroduzido clique no botão
"Salvar"/"Save": o teste continua sem depender do rótulo do botão, como na
1.2.6.

Todo o resto do teste foi mantido: criação do contato "Teste Automatizado
<carimbo>" pela interface, clique em "Criar proposta", asserções de rascunho
vazio, escopo, preencher total/parcelas, sobreposição e reutilização. Os
outros testes, que passaram, não foram alterados.

## O que NÃO mudou

- Nenhum arquivo do app: código, template do PDF (seções 03 e 07), DocTypes,
  APIs, Painel do dia, pré-preenchimento do contato (1.2.2), padrões de
  prazo e "Não incluído" (1.2.3/1.2.4), imagens do portfólio, regras de
  negócio, parcelamento, contrato, aceite e escopo.
- A ideia de imagens geradas por IA por projeto continua como passo futuro,
  sem implementação.

## Registros de teste criados

Como na 1.2.5/1.2.6, cada execução cria um contato "Teste Automatizado ..."
e uma proposta em rascunho. Não há exclusão automática ao final; o usuário
pode apagá-los manualmente se quiser.

## Versionamento e verificação

- 1.2.7 alinhada em `VERSION`, `pyproject.toml`, `setup.py`, `hooks.py`
  (`app_version`), `__init__.py`, smoke test e `install.ps1` (CUSTOM_TAG e
  estado gravado no fim).
- `manifest.json` atualizado (versão, `installer_revision`, `browser_suite`
  com "1.2.7 not yet run") e hashes regenerados (`SHA256SUMS.txt` e
  `manifest.json` conferidos sem divergência).
- `node --check` no spec alterado: OK. Leitura do trecho alterado: o
  `evaluate` não retorna mais a promise e o `waitForFunction` seguinte
  continua lá.
- Testes de tela não são executados aqui; a validação 7/7 será na instalação
  na máquina do Andrey.

## Instalação

Backup com `.\backup.ps1`, mudar o `.env` para `CUSTOM_TAG=1.2.7`, extrair o
zip numa pasta temporária e rodar `.\install.ps1` de lá. Esperado: smoke
`"version": "1.2.7"`, 4 páginas, 7 testes de tela passando.
