# Consolidação 1.1.1 — Andressa Souza Arquiteta

Data: 2026-12-09

## O que foi feito

- Consolidação da branch `feat/recover-commercial-proposal` (código 1.1.1) como
  baseline única do projeto. A partir desta versão, a `main` é a única fonte
  da verdade: nenhuma correção fora dela e nenhuma branch paralela com código
  "mais novo".
- Alinhamento da versão para `1.1.1` em todos os arquivos que declaram versão:
  `VERSION`, `manifest.json` (`version` e `installer_revision`, com
  `release_date` 2026-12-09), `app/andressa_studio/pyproject.toml`,
  `app/andressa_studio/setup.py`, `install.ps1` (`CUSTOM_TAG=1.1.1`).
  `hooks.py` (`app_version`) e `andressa_studio/__init__.py` (`__version__`)
  já estavam em `1.1.1` e não foram alterados.
- Limpeza do pacote (ver lista abaixo).
- Regeneração de `manifest.json` (hashes atualizados e entradas de arquivos
  excluídos removidas) e de `SHA256SUMS.txt` com os hashes de todos os
  arquivos presentes no pacote.
- Adicionada entrada no topo do `CHANGELOG.md` registrando esta consolidação.
- Nenhuma mudança de comportamento ou de regras de negócio nesta versão:
  é apenas consolidação e limpeza do pacote.

## Arquivos excluídos do pacote — e por quê

- `.git/` (inteiro): o pacote de release não deve viajar com o histórico do
  repositório, hooks e objetos internos. O Git continua no repositório
  original do usuário, onde pertence.
- `.env`: contém senhas e credenciais do ambiente de teste. Segredos não
  viajam junto com o código; o usuário deve recriar o `.env` a partir do
  `.env.example` (mantido no pacote) na máquina dele.
- `.install-state.json`: estado da instalação anterior (versão 1.0.0,
  instalada em 05/12/2026). Não vale para a nova baseline; será gerado
  novamente na reinstalação.
- `artifacts/pre-*/` (24 pastas de backup de hotfix, 74 arquivos):
  snapshots "antes do fix" acumulados em 05–06/12/2026. Manter esses backups
  dentro do pacote é o que alimentava a confusão de versões — qual cópia é
  a certa? O histórico fica no Git, não no ZIP.
- `artifacts/install-failure.log`: log de acesso do frontend de 05/12/2026,
  sem utilidade para a nova instalação.
- `__pycache__/` e `*.pyc`: bytecode compilado, gerado automaticamente;
  não faz parte do código-fonte.
- `tests/ui/node_modules/`: dependências do Playwright instaladas localmente;
  devem ser reinstaladas com o gerenciador de pacotes na máquina de destino.

Mantido no pacote: `artifacts/proposta-teste-v1.pdf` (exemplo de proposta
gerada), todo o `app/`, `compose.yaml`, `Dockerfile`, scripts PowerShell,
`docs/`, `tests/` (sem `node_modules`), `README.md`, `CHANGELOG.md`,
`manifest.json`, `SHA256SUMS.txt`, `VERSION` e `assets/`.

## O que NÃO foi feito

- O stash `publish-page3-hotfix/20261206-190656489-1bd3299` **NÃO foi
  aplicado**. Ele ficou fora deste pacote porque o conteúdo dele não estava
  no código consolidado e não foi possível confirmar, só pela leitura, se
  ele já foi aplicado por outro caminho ou se contém mudanças que ainda
  faltam. **Antes de aplicar, inspecione o stash no repositório original**
  (`git stash show -p`), decida se ele ainda faz sentido sobre a baseline
  1.1.1 e só então aplique e commite. Nunca aplique um stash às cegas.
- Nenhuma migração de banco foi rodada. Este pacote é só código e
  documentação; o banco de dados continua o que está na máquina do usuário.
- Rebuild Docker e `verify.ps1` **NÃO** foram executados aqui — precisam ser
  executados na máquina do usuário (ver próximos passos).
- Nenhum teste foi rodado nesta consolidação. O `TEST_REPORT.md` mantido no
  pacote é o de 05/12/2026, anterior à 1.1.1, e precisa ser regenerado
  após a verificação.

## Próximos passos (na máquina do usuário)

1. **Backup antes de tudo:** rode `backup.ps1` e anote onde o backup ficou.
2. **Recrie o `.env`** a partir do `.env.example` com as credenciais do
   ambiente de teste.
3. **Rebuild da imagem** com a tag `1.1.1` (a imagem antiga era rotulada
   `1.0.0` e podia conter código `1.1.1`).
4. **Suba o ambiente com o volume de assets da mesma build** — não
   reaproveite volume de assets de build antiga (foi o que gerou os 404
   de CSS do Frappe/ERPNext).
5. **Rode `verify.ps1`** e confira o resultado.
6. **Teste o fluxo completo:** contato → proposta → aceite → contrato →
   cliente → entrada → projeto.
7. **Só depois** avalie o stash pendente (item acima) e, se fizer sentido,
   aplique, teste novamente e commite na `main`.
8. Regra a partir daqui: nenhuma correção avulsa fora da `main`, nenhum
   hotfix sem migração correspondente, nenhum arquivo `pre-*-fix` novo.
   Se algo quebrar, volte o commit — não aplique outro hotfix por cima.
