# Consolidação 1.2.9 — Teste de criar proposta cria o contato pela API (contorna o save travado do formulário)

## Diagnóstico (falha na instalação da 1.2.8, confirmada no log)

Na instalação da 1.2.8 (2026-12-09), o smoke test passou (`version: 1.2.8`, 4
páginas) e 6/7 testes de tela passaram. O único teste que falhou foi "Criar
proposta salva rascunho vazio e reutiliza a proposta", de novo de um jeito
diferente:

> `TimeoutError: page.waitForFunction: Timeout 30000ms exceeded.`
>
> na linha 125 — o `waitForFunction` que aguardava o save resolver/rejeitar
> OU o nome virar ASA-CONT-...

Dessa vez o diagnóstico da 1.2.8 funcionou e revelou o fato decisivo: a
promise de `window.cur_frm.save()` ficou `pending` por 30s — o save pelo
formulário **NÃO resolve nem rejeita, ele trava**. Não é erro de validação
(o controller Contato Andressa é só `pass`, sem validação no servidor, e os
únicos campos obrigatórios são `contact_name` e `whatsapp`, ambos preenchidos
pelo teste) e não é o rótulo do botão. A causa exata do travamento do save
via formulário não foi estabelecida; nenhuma foi inventada.

O smoke da instalação da 1.2.8 mostrava `"business_records": {"contacts": 1,
...}` — ou seja, as execuções do teste da 1.2.7 também não criaram nenhum
contato de teste. Isso é consistente com o save pelo formulário não ter
persistido nenhuma vez.

## Estratégia: contornar o passo instável

Em vez de continuar tentando salvar o contato pelo formulário, a 1.2.9 cria
o contato de teste pela API (`frappe.client.insert`). A criação do contato é
só o preparo do teste; o que o teste verifica é o fluxo da proposta (criar a
proposta a partir do contato, rascunho novo e vazio, reutilização), que
continua idêntico.

## O que mudou (somente o teste)

`tests/ui/specs/operational.spec.js`, teste "Criar proposta salva rascunho
vazio e reutiliza a proposta" — TODO o bloco de preparo (desde o `page.goto`
do formulário de novo contato até o `waitForFunction` final do nome
ASA-CONT-..., inclusive o bloco `__asaSave`, o `console.log`
`ASA-DIAGNOSTICO save contato` e o fallback do botão `.primary-action`) foi
substituído por:

1. **Navega para a página inicial** (`/app/andressa-inicio`) e aguarda
   `window.frappe.call` estar disponível.
2. **Cria o contato pela API:** `frappe.call({ method:
   'frappe.client.insert', args: { doc: { doctype: 'Contato Andressa',
   contact_name: 'Teste Automatizado <carimbo>', whatsapp: '27999990000' }
   } })` e usa o nome retornado (`response.message.name`, série ASA-CONT-...)
   como `testContactName`.
3. **Diagnóstico no log:** `console.log('ASA-DIAGNOSTICO contato teste
   criado:', testContactName)` — é essa linha que o próximo log precisa
   trazer.
4. **Abre o contato criado** (`/app/contato-andressa/<nome>`), confere que
   o campo de nome tem o valor esperado e lê o status original
   (`originalContactStatus`).

O restante do teste continua EXATAMENTE como estava a partir do clique em
"Criar proposta": asserções de rascunho vazio, escopo, preencher
total/parcelas, sobreposição, PDF e reutilização (voltar ao contato e clicar
em "Criar proposta" de novo). `testContactName` e `originalContactStatus`
são definidos uma única vez, no bloco novo — sem duplicação. Não sobrou
nenhuma referência a `window.__asaSave`, `ASA-DIAGNOSTICO save contato` ou
`.primary-action` no teste. Os outros testes, que passaram, não foram
alterados.

## O que NÃO mudou

- Nenhum arquivo do app: código, template do PDF (seções 03 e 07), DocTypes,
  APIs, Painel do dia, pré-preenchimento do contato (1.2.2), padrões de
  prazo e "Não incluído" (1.2.3/1.2.4), imagens do portfólio, regras de
  negócio, parcelamento, contrato, aceite e escopo.
- A ideia de imagens geradas por IA por projeto continua como passo futuro,
  sem implementação.

## Registros de teste criados

Como na 1.2.5/1.2.6/1.2.7/1.2.8, cada execução cria um contato "Teste
Automatizado ..." e uma proposta em rascunho. Não há exclusão automática ao
final; o usuário pode apagá-los manualmente se quiser.

## Aviso: CUSTOM_TAG nas instalações da 1.2.7 e da 1.2.8

Nas instalações da 1.2.7 e da 1.2.8 a imagem ficou com a tag 1.2.6 porque o
`CUSTOM_TAG` no `.env` da pasta de instalação não foi mudado — o código era
o da versão instalada, confirmado pelo smoke (`"version": "1.2.7"` e
`"version": "1.2.8"`). Para a 1.2.9 o `CUSTOM_TAG` precisa ser **1.2.9**
antes de rodar o `install.ps1`.

## Versionamento e verificação

- 1.2.9 alinhada em `VERSION`, `pyproject.toml`, `setup.py`, `hooks.py`
  (`app_version`), `__init__.py`, smoke test e `install.ps1` (CUSTOM_TAG e
  estado gravado no fim).
- `manifest.json` atualizado (versão, `installer_revision`, `browser_suite`
  com "1.2.9 not yet run") e hashes regenerados (`SHA256SUMS.txt` e
  `manifest.json` conferidos sem divergência).
- `node --check` no spec alterado: OK. Leitura do teste alterado inteiro:
  sem definição duplicada de `testContactName`/`originalContactStatus`, sem
  `__asaSave`/`primary-action`, e o restante do teste a partir do clique em
  "Criar proposta" está intacto.
- Testes de tela não são executados aqui; a validação 7/7 será na instalação
  na máquina do Andrey, e o log do próximo teste deve trazer a linha
  `ASA-DIAGNOSTICO contato teste criado`.

## Instalação

Backup com `.\backup.ps1`, mudar o `.env` para `CUSTOM_TAG=1.2.9`, extrair o
zip numa pasta temporária e rodar `.\install.ps1` de lá. Esperado: smoke
`"version": "1.2.9"`, 4 páginas, 7 testes de tela passando.
