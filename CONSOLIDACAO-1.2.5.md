# Consolidação 1.2.5 — Teste de criar proposta com contato próprio

## Causa raiz

Na instalação da 1.2.4 (2026-12-09), o smoke test passou (`version: 1.2.4`, 4
páginas) e 6/7 testes de tela passaram. O único teste que falhou foi "Criar
proposta salva rascunho vazio e reutiliza a proposta": ele esperava
`total_amount` vazio ou zero e encontrou `"60,000.00"`.

O teste abria o contato real ASA-CONT-2026-00001 e clicava em "Criar
proposta". A função `create_proposal` reaproveita o rascunho existente do
contato, e o rascunho real (ASA-PROP-2026-00001) agora tem R$ 60.000,00
preenchido pelo usuário. Não é bug do app: nada na 1.2.4 mexe em valor total,
e a 1.2.4 está instalada e rodando — o instalador só marcou falha porque o
passo de testes de tela retornou código 1. O problema era o teste depender
de dado real.

## O que mudou (somente o teste)

`tests/ui/specs/operational.spec.js`, teste "Criar proposta salva rascunho
vazio e reutiliza a proposta":

- O teste não usa mais o contato real ASA-CONT-2026-00001 (não há mais
  referência a ele no teste, exceto no comentário que explica o motivo).
- Ele cria o próprio contato pela interface: abre
  `/app/contato-andressa/new-contato-andressa-teste`, preenche os campos
  obrigatórios do Contato Andressa (Nome e WhatsApp), salva e lê o nome
  gerado na série ASA-CONT-... O nome é "Teste Automatizado <AAAAMMDDHHMMSS>"
  (carimbo de data/hora), para não colidir em reexecuções.
- Só então clica em "Criar proposta" a partir desse contato. Como o contato
  de teste não tem rascunho, `create_proposal` cria um rascunho novo e vazio
  — e a asserção de `total_amount` vazio/zero volta a valer.
- Todo o resto do teste foi mantido: contato, status Rascunho, resumo do
  contato, botão Salvar, total e parcelas habilitados, lista dos 12 serviços
  de escopo, marcar/desmarcar o primeiro serviço, preencher total 12345 e
  parcelas 3 e depois voltar para 0/1 sem salvar valores comerciais,
  checagem de sobreposição (com o log ASA-DIAGNOSTICO), Gerar PDF (espera
  200), tentativa de envio que deve falhar mantendo o Rascunho, e a segunda
  parte que volta ao contato de teste, clica em "Criar proposta" e confirma
  que volta ao mesmo rascunho (reutilização).

## Registros de teste criados

Cada execução do teste cria um contato "Teste Automatizado ..." e uma
proposta em rascunho. Não há exclusão automática ao final do teste. O
usuário pode apagá-los manualmente se quiser; eles não afetam o fluxo
comercial (não são enviados, não viram contrato nem cliente).

## O que NÃO mudou

- Nenhum arquivo do app: código, template do PDF (seções 03 e 07), DocTypes,
  APIs, Painel do dia, pré-preenchimento do contato (1.2.2), padrões de
  prazo e "Não incluído" (1.2.3/1.2.4), imagens do portfólio, regras de
  negócio, parcelamento, contrato, aceite e escopo.
- A ideia de imagens geradas por IA por projeto continua como passo futuro,
  sem implementação.

## Verificação

- `node --check` no spec alterado: OK.
- Leitura do teste alterado de ponta a ponta: sem referência ao contato real
  fora do comentário explicativo; seletores usados (`contact_name`,
  `whatsapp`) são os campos obrigatórios do Contato Andressa; o botão
  "Salvar" é o mesmo já usado no teste.
- Testes de tela não são executados aqui; a validação 7/7 será na instalação
  na máquina do Andrey. Esperado: smoke `"version": "1.2.5"`, 4 páginas,
  7 testes de tela passando.
- Versão alinhada para 1.2.5 em `VERSION`, `manifest.json`, `pyproject.toml`,
  `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado
  gravado no fim) e no smoke test. Hashes de `manifest.json` e
  `SHA256SUMS.txt` regenerados. A 1.2.4 não foi tocada.
