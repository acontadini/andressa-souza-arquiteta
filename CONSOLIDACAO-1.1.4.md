# Consolidação 1.1.4 — 2026-12-09

## O que foi feito

Somente o teste de tela mudou; o aplicativo não mudou.

No teste "Criar proposta salva rascunho vazio e reutiliza a proposta" (`tests/ui/specs/operational.spec.js`), a verificação de sobreposição de campos passou a comparar **somente controles de nível superior** do formulário. Ao coletar os elementos `.form-layout .frappe-control` visíveis, ela agora descarta qualquer elemento que tenha um ancestral `.frappe-control` (filtro `!el.parentElement.closest('.frappe-control')`). O log `ASA-DIAGNOSTICO sobreposicoes:` e a falha quando houver sobreposição real foram mantidos.

Também foi corrigido o campo `tests.browser_suite` do `manifest.json`, que ainda dizia "6/6 passed" da 1.0.0: agora registra 5/6 na 1.1.2, com a falha conhecida no teste de sobreposição, corrigida na 1.1.4 (o resultado da 1.1.4 ainda não foi rodado — ele só existe depois da instalação na máquina do usuário).

A versão foi alinhada para 1.1.4 em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`, `hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim) e no smoke test. Os hashes de `manifest.json` e `SHA256SUMS.txt` foram regenerados.

## Por que essa correção

O diagnóstico da 1.1.3 mostrou exatamente o que estava acontecendo. Ao instalar a 1.1.3, o log trouxe:

```
ASA-DIAGNOSTICO sobreposicoes: ["payment_schedule x installment_number (sobreposicao 98x38px)","payment_schedule x description (sobreposicao 98x38px)","payment_schedule x due_date (sobreposicao 98x38px)","payment_schedule x amount (sobreposicao 98x38px)","payment_schedule x is_entry (sobreposicao 48x21px)"]
```

Ou seja: o teste comparava a tabela do cronograma de pagamento (`payment_schedule`) com os próprios campos das linhas dela (`installment_number`, `description`, `due_date`, `amount`, `is_entry`). Esses campos ficam dentro da caixa da tabela por desenho do Frappe — não é uma sobreposição visual real. A verificação manual no navegador (rodando o mesmo cálculo no console, na seção de pagamento, depois de preencher os valores) também não encontrou nenhuma sobreposição.

Com o filtro de nível superior, os campos das linhas da tabela deixam de ser comparados com a tabela que os contém, e a verificação passa a medir apenas sobreposições reais entre campos do formulário.

## O que NÃO foi feito

- Nenhuma mudança de comportamento, regra de negócio ou layout do aplicativo.
- Nenhuma migração de banco rodada; nenhum Docker executado aqui.
- O stash `publish-page3-hotfix/20261206-190656489-1bd3299` continua sem ser aplicado — precisa ser inspecionado no repositório original antes de aplicar (ver `CONSOLIDACAO-1.1.1.md`).

## Próximo passo (na máquina do usuário)

1. Backup com `.\backup.ps1` na pasta da instalação atual.
2. Mudar o `.env` da instalação para `CUSTOM_TAG=1.1.4` (o `.env` da pasta extraída é ignorado pelo instalador; vale só o da pasta da instalação).
3. Extrair este ZIP numa pasta temporária e rodar `.\install.ps1` de lá (se o PowerShell bloquear o script, rodar antes `Unblock-File -Path .\install.ps1`).
4. Os 6 testes de tela devem passar agora. Se algum falhar, enviar o trecho do log com `ASA-DIAGNOSTICO`.
