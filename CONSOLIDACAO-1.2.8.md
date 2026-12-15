# Consolidação 1.2.8 — Teste de criar proposta passa a diagnosticar o save do contato (e tem fallback)

## Causa

Na instalação da 1.2.7 (2026-12-09), o smoke test passou (`version: 1.2.7`, 4
páginas) e 6/7 testes de tela passaram. O único teste que falhou foi "Criar
proposta salva rascunho vazio e reutiliza a proposta", de um jeito diferente
da falha da 1.2.6:

- **1.2.6:** erro no próprio `cur_frm.save()` — `page.evaluate: Execution
  context was destroyed, most likely because of a navigation.` O Frappe
  navegava ao salvar e destruía o contexto que o Playwright aguardava. O
  salvamento provavelmente tinha acontecido; só a observação dele falhava.
- **1.2.7:** o evaluate da linha 114 (`() => { window.cur_frm.save(); }`)
  não deu erro, mas o `waitForFunction` da linha 115 estourou o timeout de
  90s:

  > `page.waitForFunction: Test timeout of 90000ms exceeded.`

  O nome do documento nunca virou ASA-CONT-... Ou seja: o save via API ou
  não completou, ou falhou silenciosamente (promise rejeitada sem
  navegação), ou completou sem atualizar o nome no formulário. O teste
  esperava 90s às cegas, sem dizer o que aconteceu no save.

Verificado no código: o controller Contato Andressa é só `pass` (sem
validação no servidor) e os únicos campos obrigatórios são `contact_name` e
`whatsapp`, ambos preenchidos pelo teste — não é validação óbvia. Nenhuma
outra causa foi inventada; o objetivo desta versão é o teste OBSERVAR o que
acontece no save em vez de esperar às cegas, e ter um fallback.

Um dado a mais, do log da instalação da 1.2.7: o smoke mostrava
`"business_records": {"contacts": 1, ...}` — ou seja, a execução do teste da
1.2.6 não criou nenhum contato de teste. Isso é consistente com o save da
1.2.6 não ter persistido (ou com o teste da 1.2.6 ter morrido antes de
confirmar), mas não prova sozinho qual das hipóteses acima vale para a
1.2.7.

## O que mudou (somente o teste)

`tests/ui/specs/operational.spec.js`, teste "Criar proposta salva rascunho
vazio e reutiliza a proposta" — o bloco das linhas ~108-115 (comentário
sobre o botão Salvar + evaluate + waitForFunction) foi substituído por:

1. **Save com desfecho registrado:** o evaluate guarda o resultado da
   promise em `window.__asaSave` — `{ state: 'pending' }`, depois
   `{ state: 'ok' }` ou `{ state: 'error', message: ... }`.
2. **Espera de 30s (não mais 90s):** o `waitForFunction` termina quando o
   save resolve/rejeita OU quando o nome vira ASA-CONT-...
3. **Diagnóstico no log:** o teste lê o estado do formulário e imprime
   `ASA-DIAGNOSTICO save contato: {"save":...,"name":...,"isNew":...,
   "dirty":...,"pageError":...}` — é essa linha que o próximo log precisa
   trazer para sabermos o que aconteceu no save.
4. **Fallback do botão Salvar:** se o save via API não resultou em
   documento salvo, o teste clica no botão da barra de ferramentas pelo
   seletor `.page-head .primary-action` (independente do rótulo
   Save/Salvar) e aguarda até 30s pelo nome ASA-CONT-...
5. **Wait final mantido:** só depois vem o `waitForFunction` do nome
   ASA-CONT-... As linhas seguintes (`testContactName`,
   `originalContactStatus`, clique em "Criar proposta" etc.) estão
   exatamente como estavam.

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

Como na 1.2.5/1.2.6/1.2.7, cada execução cria um contato "Teste
Automatizado ..." e uma proposta em rascunho. Não há exclusão automática ao
final; o usuário pode apagá-los manualmente se quiser.

## Aviso: CUSTOM_TAG na instalação da 1.2.7

Na instalação da 1.2.7 a imagem ficou com a tag 1.2.6 porque o `CUSTOM_TAG`
no `.env` da pasta de instalação não tinha sido mudado para 1.2.7 — o código
era 1.2.7, confirmado pelo smoke (`"version": "1.2.7"`). Para a 1.2.8 o
`CUSTOM_TAG` precisa ser **1.2.8** antes de rodar o `install.ps1`.

## Versionamento e verificação

- 1.2.8 alinhada em `VERSION`, `pyproject.toml`, `setup.py`, `hooks.py`
  (`app_version`), `__init__.py`, smoke test e `install.ps1` (CUSTOM_TAG e
  estado gravado no fim).
- `manifest.json` atualizado (versão, `installer_revision`, `browser_suite`
  com "1.2.8 not yet run") e hashes regenerados (`SHA256SUMS.txt` e
  `manifest.json` conferidos sem divergência).
- `node --check` no spec alterado: OK. Leitura do trecho alterado: o bloco
  novo está completo (evaluate com `__asaSave`, `waitForFunction` com
  timeout 30000, `console.log` ASA-DIAGNOSTICO, fallback do botão
  `.primary-action`, `waitForFunction` final).
- Testes de tela não são executados aqui; a validação 7/7 será na instalação
  na máquina do Andrey, e o log do próximo teste deve trazer a linha
  `ASA-DIAGNOSTICO save contato`.

## Instalação

Backup com `.\backup.ps1`, mudar o `.env` para `CUSTOM_TAG=1.2.8`, extrair o
zip numa pasta temporária e rodar `.\install.ps1` de lá. Esperado: smoke
`"version": "1.2.8"`, 4 páginas, 7 testes de tela passando.
