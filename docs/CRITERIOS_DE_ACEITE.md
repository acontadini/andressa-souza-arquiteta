# Critérios de aceite V1.0

## Instalação

- [ ] Instala em uma linha no PowerShell 5.1+.
- [ ] Projeto, site, porta e volumes são exclusivos da V1.
- [ ] A instalação anterior continua em execução e inalterada.
- [ ] O banco comercial da V1 inicia sem Contatos, Propostas, Contratos, Clientes, Recebimentos, Projetos ou conteúdo fictício.
- [ ] O instalador falha de modo explícito, grava logs e nunca usa `docker compose down -v`.

## Interface

- [ ] Login e `/app/andressa-inicio` abrem sem carregamento infinito.
- [ ] Marca visível: “Andressa Souza Arquiteta”.
- [ ] Paleta somente preto, cinza e branco.
- [ ] Menu operacional contém exatamente as quatro áreas e 11 itens definidos.
- [ ] Financeiro contém exatamente Recebimentos e Contas a pagar.
- [ ] Opções genéricas do ERP não aparecem à usuária operacional.
- [ ] A conta Administrator preserva manutenção técnica.

## Fluxo funcional

- [ ] Contato pode ser criado com os dados mínimos.
- [ ] Proposta herda o Contato e recebe escopo por checkboxes.
- [ ] PDF da Proposta abre com identidade e valores.
- [ ] WhatsApp abre somente por ação da usuária e leva o link de aceite.
- [ ] Aceite grava data, IP e situação.
- [ ] Contrato herda Proposta/Contato e permite CPF, endereço, datas e parcelas.
- [ ] Assinatura exige PDF e data real.
- [ ] Cliente e Fatura da entrada só são criados após assinatura.
- [ ] Termos de contrato assinado não podem ser alterados.
- [ ] Recebimento parcial reduz saldo sem liberar Projeto.
- [ ] Quitação integral habilita Iniciar projeto.
- [ ] Lembrete aparece nos três dias anteriores e nunca é enviado automaticamente.

## Operação

- [ ] `verify.ps1` passa.
- [ ] `backup.ps1` produz banco, arquivos e hashes.
- [ ] `rollback.ps1` para apenas a V1 sem apagar volumes.
- [ ] Restauração aceita um diretório de backup.
- [ ] Immich, Postiz e n8n iniciam desativados.
