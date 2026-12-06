# Andressa Souza Arquiteta V1.0

Baseline limpa e única para operação do escritório, construída sobre ERPNext/Frappe sem expor o ERP genérico à usuária operacional.

## O que esta versão entrega

- **Comercial:** Contatos, Propostas, Contratos e Clientes.
- **Escritório:** Projetos, Tarefas e Agenda.
- **Financeiro:** Recebimentos e Contas a pagar.
- **Marketing:** Banco de conteúdo e Publicações.
- Identidade monocromática em preto, cinza e branco.
- Proposta rastreável, escopo por checkboxes, PDF personalizado e link de aceite enviado pelo WhatsApp.
- Contrato criado a partir da proposta, com CPF, endereço, datas e parcelas configuráveis.
- Cliente criado somente depois do registro da assinatura.
- Contrato assinado protegido contra alteração dos termos.
- Entrada com recebimentos parciais e prevenção de duplicidade por referência.
- Projeto liberado somente quando o saldo integral da entrada chegar a zero.
- Lembrete assistido nos três dias anteriores ao vencimento: o sistema mostra o botão, mas **nunca envia automaticamente**.
- Immich, Postiz e n8n disponíveis como integrações opcionais e desativadas por padrão.

## Instalação isolada — uma linha no PowerShell

Pré-requisito: Docker Desktop aberto, com Docker Compose v2.

1. Salve `andressa-souza-arquiteta-v1.0-corrigido.zip` em **Downloads**.
2. Abra o PowerShell em qualquer pasta e execute esta linha inteira:

```powershell
$zip=Join-Path $HOME 'Downloads\andressa-souza-arquiteta-v1.0-corrigido.zip'; $tmp=Join-Path $env:TEMP 'andressa-v1-installer-corrigido'; if(Test-Path $tmp){Remove-Item $tmp -Recurse -Force}; Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force; & "$tmp\andressa-souza-arquiteta-v1.0\install.ps1"
```

O instalador:

1. cria `C:\Users\<usuário>\Andressa-Souza-Arquiteta-V1`;
2. gera senhas fortes localmente;
3. usa o projeto Docker `andressa_v1`, banco e volumes novos;
4. publica a nova aplicação na porta **8091**;
5. não abre, altera, para ou remove a instalação anterior;
6. executa smoke tests e testes reais no Chromium;
7. só declara sucesso se as validações passarem;
8. ao reinstalar, preserva `.env`, banco, backups, artefatos e volumes existentes da V1.

Acesso: `http://localhost:8091/app/andressa-inicio`.

As credenciais geradas aparecem no final do instalador e ficam apenas no arquivo local `.env`. O arquivo `.env` não faz parte do ZIP.

## Primeiro uso

1. Entre com `andressa@local.test` e a senha mostrada pelo instalador.
2. Confirme a Home e os 11 itens do menu operacional.
3. Cadastre o primeiro Contato.
4. Crie a Proposta pelo botão do Contato.
5. Ajuste escopo, valor, número de parcelas e prazo; salve.
6. Gere o PDF e use **Enviar pelo WhatsApp**.
7. Depois do aceite, clique em **Preparar contrato**.
8. Complete CPF, endereço, datas e parcelas; salve e gere o PDF.
9. Anexe o PDF assinado e registre a data real da assinatura.
10. Registre a entrada, inclusive em pagamentos parciais.
11. Depois da quitação, clique em **Iniciar projeto**.

## Administração técnica separada

A conta `Administrator` mantém o Desk completo para manutenção. A conta `andressa@local.test` recebe somente o perfil **Andressa Operacional**, a navegação personalizada e permissões limitadas. Isso preserva os recursos maduros do ERPNext sem mostrá-los na rotina do escritório.

## Validação

Execute na pasta instalada:

```powershell
.\verify.ps1
```

A validação inclui estado dos containers, `bench doctor`, smoke test dos DocTypes e formatos de impressão e testes de interface em Chromium para Home, menus, Recebimentos, listas centrais e viewport móvel.

## Backup

```powershell
.\backup.ps1
```

O script cria um backup com banco, arquivos públicos e privados, `.env`, configuração resolvida, metadados da imagem e hashes SHA-256 em `backups\AAAAmmdd-HHMMSS`.

## Rollback

Parar/remover somente os containers V1, sempre preservando volumes e dados:

```powershell
.\rollback.ps1
```

Restaurar um backup na V1:

```powershell
.\rollback.ps1 -BackupDirectory '.\backups\AAAAmmdd-HHMMSS'
```

Nenhum modo de rollback aponta para o projeto, site, porta ou volumes da instalação anterior.

## Estrutura

- `app/andressa_studio/`: aplicação Frappe consolidada; não contém hotfixes concorrentes.
- `compose.yaml`: ambiente isolado.
- `install.ps1`, `verify.ps1`, `backup.ps1`, `rollback.ps1`: ciclo operacional reproduzível.
- `tests/`: testes unitários, estáticos e de interface.
- `docs/`: arquitetura, critérios de aceite e operação.
- `manifest.json`, `SHA256SUMS.txt`, `TEST_REPORT.md`: rastreabilidade da entrega.

## Segurança e limites

- Troque as senhas depois do primeiro acesso e proteja o arquivo `.env`.
- O link de aceite usa token aleatório longo; compartilhe-o somente com o cliente.
- A V1.0 não envia e-mails, WhatsApp, cobranças ou publicações automaticamente.
- A V1.0 não integra assinatura eletrônica certificada; registra o PDF assinado e a data real.
- As integrações opcionais não fazem chamadas externas até serem ativadas e configuradas.
- Para exposição na internet, adicione HTTPS, DNS, política de backup externo e endurecimento de infraestrutura; a composição entregue é voltada ao uso local isolado.


## Revisão corrigida do instalador

Esta revisão elimina o uso da variável automática `$Args` e passa ao executável `docker` uma lista explícita composta por `compose`, `--project-name`, `andressa_v1` e o subcomando. A correção foi aplicada também a `verify.ps1`, `backup.ps1` e `rollback.ps1`. O fluxo normal e o tratamento de falha nunca usam `--volumes` nem `down -v`.
