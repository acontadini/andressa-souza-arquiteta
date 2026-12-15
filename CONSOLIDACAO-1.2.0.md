# Consolidação 1.2.0 — Painel do dia (2026-12-09)

## O que foi construído

Nova Desk page **"Painel do dia"** (`/app/andressa-painel-dia`), primeira do menu
lateral (antes de Contatos) e com atalho na página inicial. Em uma tela só, ela
mostra:

- **Hoje** — recebimentos com vencimento hoje, com cliente, vencimento, previsto,
  recebido, falta, situação e o link "Lembrar pelo WhatsApp" quando o lembrete
  está devido (nunca automático: só abre o WhatsApp quando a Andressa clica).
- **Próximos 7 dias** — recebimentos com vencimento nos próximos 7 dias.
- **Propostas aguardando aceite** — propostas com status "Enviada", com cliente,
  valor total e dias desde o envio, com link para abrir a proposta.
- **Projetos ativos** — projetos com status "Open", com cliente e % concluído.
- **Este mês** — previsto x recebido dos recebimentos com vencimento no mês corrente.
- **Contatos pendentes** — contatos aguardando retorno, com link para abrir o contato.

Listas vazias mostram "Nenhum item." em vez de quebrar.

## Arquivos criados / alterados

- **Criados:** `app/.../page/andressa-painel-dia/` (`__init__.py`,
  `andressa-painel-dia.json`, `andressa-painel-dia.js`).
- **Alterados (app):** `api/dashboard.py` (nova função `daily_panel`),
  `public/js/andressa_app.js` (menu lateral + navegação contextual),
  `page/andressa_inicio/andressa_inicio.js` (atalho "Painel do dia").
- **Alterados (testes):** `tests/smoke.py` (página exigida, páginas 3 → 4),
  `tests/ui/specs/operational.spec.js` (um teste novo para o painel; os
  testes existentes não foram alterados).

## APIs reutilizadas (nada reinventado)

- `financial.receivables` — mesmos campos e mesma ordenação da tela de
  Recebimentos; o Painel do dia só filtra por vencimento (hoje / próximos 7
  dias / mês corrente).
- Critério de projetos ativos da `dashboard.home` — Project nativo com status
  "Open".
- Status real de proposta enviada — "Enviada", conforme `commercial.py`
  (`mark_proposal_sent`).

## Limitações conhecidas

1. **Contatos pendentes (aproximação):** o DocType Contato Andressa não tem
   campo de data de último contato — só os campos padrão creation/modified.
   Por isso "sem retorno" aqui significa status **Novo** ou **Em conversa**,
   ordenado pelo menos recente, e os dias exibidos são **desde a última
   modificação**, não desde o último contato real. Para medir "sem retorno há
   3 dias" de verdade, será preciso um campo novo (ex.: "Último contato em")
   numa versão futura — e isso é mudança de DocType, fora do escopo desta.
2. **Dias desde o envio da proposta (aproximação):** Proposta Andressa não
   tem campo de data de envio; os dias exibidos usam a última modificação.
   O envio salva o documento, então costuma coincidir, mas uma edição
   posterior à proposta zeraria a contagem.
3. **Projetos ativos:** só os projetos criados no ERPNext aparecem. Projetos
   ainda sem entrada quitada (sem Project criado) não aparecem — o que é o
   comportamento esperado do fluxo atual.
4. **Recebimentos:** o Painel do dia chama `receivables()`, que sincroniza o
   estado financeiro dos contratos (mesmo comportamento da tela de
   Recebimentos e da home).

## O que NÃO mudou

- Nenhum DocType criado ou alterado; nenhuma migration.
- Nenhuma regra de parcelamento, contrato, aceite ou recebimento tocada.
- Nenhum envio automático: o painel só mostra links de lembrete, como a tela
  de Recebimentos.

## Próximo passo (na máquina do usuário)

1. Backup: `.\backup.ps1` na pasta da instalação.
2. Mudar o `.env` para `CUSTOM_TAG=1.2.0`.
3. Extrair este ZIP numa pasta temporária e rodar `.\install.ps1` de lá
   (desbloquear o script com `Unblock-File` se o PowerShell reclamar).
4. Abrir `/app/andressa-painel-dia` e conferir as seis seções. O instalador
   roda o smoke test (agora com 4 páginas) e os testes de tela, incluindo o
   teste novo do painel — devem ser 7 testes passando.
