# Consolidação 1.2.3 — 2026-12-09

## O que mudou

### 1. Etapas detalhadas na seção 03 do PDF da proposta

**Motivo:** na proposta manual do Thiago, as etapas eram uma seção própria,
com descrição e prazo em cada uma. Na automatizada, a seção "Como
trabalharemos" tinha virado 4 passos genéricos de uma linha, e o Andrey
sentiu falta das etapas. A prévia em
`workspace/andressa-studio-v123-preview/preview-1.2.3-etapas-consideracoes.html`
foi aprovada por ele antes de gerar esta versão.

**Mudança (template `proposta_andressa.html`):** os 4 passos passaram a ser:

- **01 Entrevista** — Levantamento de dados e plano de necessidades: captar
  o que você necessita, seus sonhos, exigências e gostos para um projeto
  personalizado.
- **02 Estudo preliminar** — Após captar as informações necessárias, é
  elaborado um pré-projeto, chamado de estudo preliminar. **Prazo: até 07
  dias úteis após o levantamento.**
- **03 Imagens em 3D** — Para uma melhor compreensão de como ficará o
  espaço, é feito um projeto em 3D, com a paleta de cores e texturas
  escolhidas para dar início ao projeto executivo.
- **04 Projeto executivo** — Após a escolha e definição de todos os
  ambientes, é dado início ao projeto executivo, com todas as plantas e
  seus respectivos detalhamentos. **Prazo: 20 a 30 dias úteis.**

Os prazos em negrito vêm dos campos do documento (`preliminary_deadline`,
`execution_deadline`), não fixos no HTML: se o campo estiver vazio, o
template mostra o padrão. As células de prazos da seção também passam a
mostrar o padrão quando o campo está vazio (antes, a célula sumia). Mantidas
a nota de contagem dos prazos (após assinatura do contrato, quitação da
entrada e envio das informações iniciais; suspensos enquanto houver
aprovação pendente do cliente) e acrescentada a frase dos imprevistos no
rodapé da seção: "Nenhuma obra é perfeita do começo ao fim — sempre
ocorrem alguns imprevistos. Mas não precisa se preocupar: no final, sempre
dá tudo certo!"

**Prazos como padrão pré-preenchido (controlador `proposta_andressa.py`):**
novo `DEFAULT_DEADLINES` — `preliminary_deadline` = "até 07 dias úteis
após o levantamento" e `execution_deadline` = "20 a 30 dias úteis" —
aplicado no `before_insert` só quando o campo está vazio, nunca
sobrescrevendo, no mesmo padrão do `DEFAULT_COMMERCIAL_TERMS`. A Andressa
pode alterar os prazos por proposta no formulário. `estimated_days` não
mudou.

### 2. Nova seção 07 "Considerações gerais" no PDF

**Motivo:** na proposta manual, as considerações gerais eram uma página
inteira (assessoria inclusa + lista do que não está incluído). Na
automatizada, tudo tinha sido condensado num único cartão "Não incluído"
com uma frase, e a assessoria inclusa tinha sumido.

**Mudança (template):** nova seção 07, depois da 06 Condições comerciais e
antes de Próximos passos (que passa a ser a seção 08, página 10), com o
conteúdo da prévia aprovada:

- Título "Transparência antes de começar." e subtítulo "O que está incluso
  no valor do projeto — e o que não está."
- Destaque: "Incluso no valor do projeto: assessoria de projeto de
  arquitetura junto à empresa executora da obra."
- Lista "O que não está incluído" com os 7 itens da proposta original:
  notas fiscais e impostos; cópias heliográficas, xerográficas, plotagem e
  fotografias; orçamento da obra; taxas de ART/RRT e aprovações em órgãos
  públicos; mobiliário não embutido, objetos de decoração e
  eletrodomésticos; alterações após a aprovação de cada etapa; outros itens
  não especificados nesta proposta.
- Nota: itens fora do escopo poderão ser avaliados em aditivo antes da
  contratação; revisões, aprovações e entrega seguem na seção 06.

**Fonte da lista:** o campo `not_included` do documento. O padrão em
`DEFAULT_COMMERCIAL_TERMS` passou da frase única ("Taxas públicas, ART/RRT,
execução da obra e serviços fora do escopo.") para esses 7 itens, um por
linha. O `build_proposal_context` (`proposal_print.py`) expõe
`not_included_lines` (via o `_split_lines` já existente, que divide por
quebra de linha e ponto e vírgula) e o template renderiza cada linha como
item de lista. Se a Andressa digitar um texto diferente no campo "Não
incluído", o texto dela é renderizado do mesmo jeito (uma linha por item).
Nenhum outro item foi inventado.

**Seção 06 sem duplicação:** o cartão "Não incluído" passou a dizer apenas
"Ver seção 07 · Considerações gerais." Todo o resto da 06 fica igual.

### 3. Detalhe para a proposta já existente (ASA-PROP-2026-00001)

- A proposta já tem o texto antigo de "Não incluído" gravado no documento,
  então o `before_insert` não a altera: a nova lista de 7 itens só aparece
  nela se a Andressa apagar o campo "Não incluído" no formulário e salvar
  (o contexto do PDF usa o padrão quando o campo está vazio).
- Os prazos padrão também só valem para propostas novas; nas já existentes,
  os campos `preliminary_deadline`/`execution_deadline` estão vazios e o
  template mostra o padrão.

## O que NÃO mudou

- **Imagens do portfólio não foram alteradas:** o mecanismo atual de slots
  (`portfolio_images`, imagens `portfolio-1..3.png` e `andressa-1..3.png`)
  fica exatamente como está — nenhuma imagem foi gerada, trocada ou
  inventada nesta versão.
- Nenhuma regra de negócio, parcelamento, contrato, aceite, escopo, painel
  do dia, pré-preenchimento do contato (1.2.2) ou testes. Só o template do
  PDF da proposta, o contexto de impressão e os padrões do controlador
  mudaram. O PDF continua com as mesmas páginas, mais a nova seção 07
  (10 páginas no total).

## Próximo passo futuro (não implementado): imagens por IA por projeto

O usuário aprovou a ideia de que as imagens do portfólio/antes-depois da
proposta sejam geradas por IA dependendo do projeto, usando fotos de
projetos parecidos da Andressa como referência. Isso **não** foi
implementado na 1.2.3: precisa das fotos de referência dela (quais projetos
usar como base, por tipologia) e de uma decisão sobre onde a geração
acontece (na hora de criar a proposta, com revisão da Andressa antes de
enviar). Quando ele enviar as fotos de referência, o passo é: campo(s) de
imagem por proposta (antes/depois) + geração com aprovação humana, sem
publicar nada automaticamente.

## Versão

1.2.3 alinhada em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`,
`hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim)
e no smoke test. Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## Próximo passo (na máquina do usuário)

1. Backup com `.\backup.ps1` na pasta da instalação.
2. **Mudar o `.env` para `CUSTOM_TAG=1.2.3` antes de instalar.** Conferir
   no log do build a linha
   `naming to ... andressa-souza-arquiteta:1.2.3`.
3. Extrair o ZIP numa pasta temporária e rodar `.\install.ps1` de lá
   (desbloquear o script antes, se o Windows bloquear:
   `Unblock-File -Path .\install.ps1`).
4. Esperado: smoke test com `"version": "1.2.3"` e 4 páginas, e **7 testes
   de tela passando**.
5. Depois, criar uma nova proposta e gerar o PDF: conferir a seção 03 com
   as 4 etapas detalhadas e os prazos em negrito, e a nova seção 07
   "Considerações gerais" com a assessoria inclusa e os 7 itens de
   exclusão. Na proposta ASA-PROP-2026-00001, os prazos aparecem com o
   padrão mesmo sem preencher; a lista nova de exclusões só aparece se o
   campo "Não incluído" for apagado e a proposta salva de novo.
