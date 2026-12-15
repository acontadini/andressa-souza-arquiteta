# Consolidação 1.2.4 — 2026-12-09

## Causa raiz

Na 1.2.3 os novos padrões foram colocados só no servidor
(`DEFAULT_DEADLINES` e `DEFAULT_COMMERCIAL_TERMS` no `before_insert` do
controlador da proposta, que só roda no Salvar). Mas o formulário de nova
proposta é preenchido na tela pelos valores `default` do JSON do DocType
(`proposta_andressa.json`). Por isso:

- `preliminary_deadline` e `execution_deadline` não tinham `default` no JSON
  e abriam vazios ao criar uma proposta do zero;
- `not_included` ainda tinha o `default` antigo de uma linha no JSON
  ("Taxas públicas, ART/RRT, execução da obra e serviços fora do escopo."),
  que preenchia o campo na tela e ainda impedia o `before_insert` de aplicar
  a lista nova — o `before_insert` só preenche campo vazio;
- Revisões, Aprovações e Entrega apareciam certos porque já tinham `default`
  no JSON.

O Andrey confirmou criando uma proposta do zero e mandando o print: os dois
prazos vazios e o "Não incluído" com o texto antigo de uma linha.

## O que mudou

Só o arquivo
`app/andressa_studio/andressa_studio/andressa_studio/doctype/proposta_andressa/proposta_andressa.json`:

- `preliminary_deadline` → `default`: "até 07 dias úteis após o levantamento";
- `execution_deadline` → `default`: "20 a 30 dias úteis";
- `not_included` → `default`: a lista de 7 itens da 1.2.3, um por linha,
  idêntica ao texto já definido em `DEFAULT_COMMERCIAL_TERMS`:
  "Notas fiscais e impostos", "Cópias heliográficas, xerográficas, plotagem
  e fotografias", "Orçamento da obra", "Taxas de ART/RRT e aprovações em
  órgãos públicos", "Mobiliário não embutido, objetos de decoração e
  eletrodomésticos", "Alterações após a aprovação de cada etapa", "Outros
  itens não especificados nesta proposta".

Verificado por comparação direta: o texto da lista no JSON é idêntico ao de
`DEFAULT_COMMERCIAL_TERMS`, e o `default` antigo de uma linha não existe
mais no JSON. Nenhum outro `default` e nenhum outro campo do DocType mudou.

Os padrões do servidor (`DEFAULT_DEADLINES` e `DEFAULT_COMMERCIAL_TERMS`
no `before_insert`) foram mantidos como estão — passam a ser o fallback
para propostas criadas por API — e agora batem com o JSON.

## Propostas já salvas não mudam (intencional)

Mudar `default` no JSON do DocType só vale para propostas novas. Propostas
já salvas (ex.: ASA-PROP-2026-00001) mantêm o texto gravado — o sistema
nunca sobrescreve texto salvo. Para a lista nova de 7 itens aparecer na
ASA-PROP-2026-00001, apagar o campo "Não incluído" no formulário e salvar;
para os prazos novos, apagar os campos de prazo e salvar (o `before_insert`
não re-preenche em propostas já existentes; o template mostra o padrão
quando o campo está vazio). A instalação na máquina do Andrey roda migrate,
que aplica a mudança do JSON do DocType.

## O que NÃO mudou

- Template do PDF, seções 03 e 07, regras de negócio, parcelamento,
  contrato, aceite, escopo, painel do dia, pré-preenchimento do contato
  (1.2.2), imagens do portfólio e testes.
- A ideia aprovada de imagens geradas por IA por projeto, a partir de fotos
  de projetos parecidos da Andressa, continua como passo futuro (precisa das
  fotos de referência dela), como registrado na 1.2.3.

## Verificação

- `python -m json.tool` / leitura do JSON: válido; os 3 `defaults` novos
  conferidos no arquivo.
- Comparação direta JSON × `DEFAULT_COMMERCIAL_TERMS`: lista idêntica;
  `default` antigo de uma linha não existe mais no JSON.
- `python -m py_compile` no controlador da proposta: OK (sem alteração de
  código nesta versão, compilado por garantia).
- Hashes: `SHA256SUMS.txt` e `manifest.json` regenerados e conferidos.
- 1.2.3 intacta (VERSION ainda 1.2.3, JSON com os `defaults` antigos).
