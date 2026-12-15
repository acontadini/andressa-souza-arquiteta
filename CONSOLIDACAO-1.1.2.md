# Consolidação 1.1.2 — 2026-12-09 — correção dos testes de tela

Versão corrigida a partir da baseline consolidada 1.1.1. Foram feitas **apenas as duas correções abaixo** (mais o alinhamento de versão). Nenhuma regra de negócio foi alterada e nenhuma lógica de parcelamento foi mexida.

## Correção 1 — Recebimentos: texto do lembrete assistido

- Arquivo: `app/andressa_studio/andressa_studio/andressa_studio/page/andressa_recebimentos/andressa_recebimentos.js`
- O teste de tela `tests/ui/specs/operational.spec.js` procura o texto **"só são enviados quando você clica"**, mas a página dizia "o WhatsApp só abre quando você clica".
- O parágrafo final da página agora diz:
  > "O aviso aparece três dias antes de cada vencimento. Nenhuma mensagem é enviada automaticamente: os lembretes só são enviados quando você clica."
- Comportamento inalterado: continua sem envio automático de mensagens.

## Correção 2 — Proposta: campo "Quantidade de parcelas" editável

- Arquivo: `app/andressa_studio/andressa_studio/andressa_studio/doctype/proposta_andressa/proposta_andressa.json`
- O campo `installments` (Int, "Quantidade de parcelas", padrão 2, obrigatório) tinha `"read_only": 1`. Campo somente leitura não tem `<input>` na tela do Frappe, então o teste de tela não encontrava o elemento para digitar.
- O `read_only` foi removido. Nenhum outro campo foi alterado e nenhum handler novo foi criado em `proposta_andressa.js`.

## Divergência conhecida (não corrigida nesta versão)

No modo de pagamento padrão ("Entrada + saldo em 30 dias"), o JavaScript recalcula o cronograma sempre que o valor total muda e fixa `installments` em 2 (`rebuildDefaultSchedule` em `proposta_andressa.js`). Ou seja: o campo agora é editável na tela, mas o valor digitado pode ser sobrescrito ao alterar o valor total no modo padrão. No modo personalizado, o valor reflete a quantidade de linhas do cronograma (`renumberCustomSchedule`). Se essa divergência voltar a incomodar, a decisão a tomar é: ou o teste passa a mudar a quantidade de parcelas pelas linhas do cronograma (modo personalizado), ou o modo padrão deixa de recalcular `installments`. Não foi decidido aqui.

## Alinhamento de versão 1.1.2

- `VERSION`, `manifest.json` (version e installer_revision, release_date 2026-12-09), `pyproject.toml`, `setup.py`, `hooks.py` (`app_version`), `__init__.py` (`__version__`), `install.ps1` (template de `.env` com `CUSTOM_TAG=1.1.2` e estado gravado no fim do script com `version='1.1.2'`, `installer_revision='1.1.2'`) e o smoke test (`tests/smoke.py`, que relata a versão) dizem 1.1.2.
- Correção de um resíduo da 1.1.1: o `install.ps1` da versão anterior ainda gravava o estado como `version='1.0.0'` / `installer_revision='corrigido.1'`; agora grava 1.1.2.
- `CHANGELOG.md` ganhou a entrada da 1.1.2 no topo.
- `CONSOLIDACAO-1.1.1.md` foi mantido neste pacote como histórico.
- Hashes de `manifest.json` e `SHA256SUMS.txt` foram regenerados para os arquivos desta versão.

## O que NÃO foi feito

- Nenhuma migração de banco foi rodada, nenhum Docker foi executado e nenhum teste foi rodado aqui — a validação é desta máquina de preparo, por leitura de texto.
- O stash `publish-page3-hotfix/20261206-190656489-1bd3299` continua sem ser aplicado (ver `CONSOLIDACAO-1.1.1.md`).

## Próximo passo — na máquina do usuário

1. Fazer backup da instalação atual: `.\backup.ps1` (na pasta da instalação antiga).
2. **Antes de instalar, mudar o `.env` da instalação atual: `CUSTOM_TAG=1.1.1` → `CUSTOM_TAG=1.1.2`.** É o `.env` que manda na tag da imagem; sem essa mudança, o Docker construiria com a tag antiga.
3. Extrair este ZIP numa pasta temporária (não por cima da instalação antiga) e rodar `.\install.ps1` de dentro dela. O instalador copia a baseline para `$HOME\Andressa-Souza-Arquiteta-V1`, preserva `.env`, banco e volumes, reconstrói a imagem, roda o smoke test e os testes de tela.
4. Esperar o resultado dos 6 testes de tela — as duas falhas da 1.1.1 (Recebimentos e Criar proposta) devem passar agora.
5. Testar o fluxo na mão em `http://localhost:8091/app/andressa-inicio`: contato → proposta → aceite → contrato → cliente → entrada → projeto.
6. Se falhar, ver `artifacts\install-failure.log` e restaurar com `.\rollback.ps1 -BackupDirectory "<pasta do backup>"`. Não rodar `docker compose down -v`.
