# Changelog

## 1.0.0-corrigido.1 — 05/12/2026

- Corrigida a passagem de argumentos ao Docker Compose no Windows PowerShell 5.1.
- Removido o uso da variável automática/reservada `$Args` dos quatro scripts PowerShell.
- Adicionado teste de regressão da sequência exata de argumentos e das proteções de dados.
- Reinstalação preserva `.env`, banco, backups, artefatos e volumes existentes.
- Nenhum script do pacote usa `--volumes` ou `down -v`.

## 1.0.0 — 05/12/2026

- Criada baseline limpa e única; nenhum hotfix anterior foi carregado.
- Adicionado ambiente Docker isolado com banco e volumes novos.
- Criada navegação operacional limitada às quatro áreas aprovadas.
- Implementado fluxo Contato → Proposta → Contrato → Cliente → Entrada → Projeto.
- Adicionados PDF, aceite por link enviado no WhatsApp, assinatura, imutabilidade e recebimento parcial.
- Adicionados lembrete assistido, Contas a pagar e Marketing básico.
- Adicionadas integrações opcionais desativadas por padrão.
- Adicionados instalador, validação, backup, restauração e remoção segura.
- Adicionadas suítes unitária, estática, smoke e Playwright.
