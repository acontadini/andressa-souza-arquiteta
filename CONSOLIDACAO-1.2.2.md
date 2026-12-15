# Consolidação 1.2.2 — 2026-12-09

## O que mudou

### 1. Pré-preenchimento da proposta já na tela ao escolher o contato

**Motivo:** na 1.2.1 o pré-preenchimento só acontecia no servidor, no
momento do Salvar (`create_proposal`, `before_insert`, `before_save`).
Ao abrir uma nova proposta e escolher o contato, a tela ficava toda vazia
— título, área, tipo, descrição, briefing e necessidades — e o Andrey
pediu que os valores já viessem preenchidos na tela, independente do
status: a Andressa pode alterar se quiser, mas vir preenchido adianta a
vida.

**Correção (client-side):** nova função `prefillProposalFromContact(frm)`
em `andressa_app.js`:

- Busca o Contato Andressa via `frappe.db.get_doc` e preenche **somente
  campos vazios** — nunca sobrescreve texto já digitado:
  - `project_type` ← `desired_service` (Serviço desejado)
  - `project_location` ← `city` (Cidade)
  - `project_summary` ← `notes` (Observações)
  - `briefing` ← `notes` (Observações)
  - `client_needs` ← `notes` (Observações)
- Protege contra corrida: captura o contato selecionado antes do `await`
  e só aplica se `frm.doc.contact` ainda for o mesmo depois da leitura.
- Chamada no handler `contact(frm)` (depois de
  `renderProposalContactSummary`) e no `refresh` quando a proposta é nova
  (`frm.is_new()`) e já tem contato setado.
- Usa `frm.set_value` para cada campo vazio, então o formulário fica
  marcado como alterado e o Salvar grava os valores.

**Correção (server-side):** o `before_save` do controlador da proposta
(`proposta_andressa.py`) não exige mais status "Rascunho": preenche
`briefing` e `client_needs` vazios a partir das Observações do contato em
qualquer status, sempre só em campos vazios. O `before_insert` continua
como está (já preenchia tipo, localização, descrição, briefing e
necessidades na criação, sem sobrescrever).

### 2. O que NÃO foi preenchido — e por quê

- **Título do projeto (`project_title`), área aproximada
  (`project_area`) e prioridades (`project_priorities`)** não têm fonte no
  contato: o DocType Contato Andressa só tem nome, situação, WhatsApp,
  e-mail, cidade, serviço desejado, origem e Observações. Não há de onde
  copiar esses três valores, então eles continuam vazios para a Andressa
  preencher em cada proposta. Nenhum valor foi inventado.
- Limite conhecido (o mesmo da 1.2.1): se as Observações do contato
  estiverem vazias, `project_summary`, `briefing` e `client_needs` não têm
  o que copiar — o conteúdo precisa ser registrado no contato ou na
  proposta.

## O que NÃO mudou

Nenhuma regra de negócio, parcelamento, contrato, aceite, escopo, PDF,
painel, testes existentes ou outros fluxos. Só o momento do
pré-preenchimento mudou: antes só no Salvar, agora também na tela, ao
escolher o contato.

## Versão

1.2.2 alinhada em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`,
`hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim)
e no smoke test. Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## Próximo passo (na máquina do usuário)

1. Backup com `.\backup.ps1` na pasta da instalação.
2. **Mudar o `.env` para `CUSTOM_TAG=1.2.2` antes de instalar.** Conferir
   no log do build a linha
   `naming to ... andressa-souza-arquiteta:1.2.2`.
3. Extrair o ZIP numa pasta temporária e rodar `.\install.ps1` de lá
   (desbloquear o script antes, se o Windows bloquear:
   `Unblock-File -Path .\install.ps1`).
4. Esperado: smoke test com `"version": "1.2.2"` e 4 páginas, e **7 testes
   de tela passando**.
5. Depois, criar uma nova proposta, escolher o contato ASA-CONT-2026-00001
   e conferir na tela: tipo de projeto, localização, descrição, briefing e
   necessidades já preenchidos (se as Observações do contato tiverem
   conteúdo); título, área e prioridades vazios para preencher. Editar um
   campo preenchido e trocar o contato não deve apagar o texto digitado.
