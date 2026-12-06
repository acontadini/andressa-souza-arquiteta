# Arquitetura da baseline V1.0

## Princípios

1. Uma única implementação ativa por função.
2. Nenhum arquivo com sufixo de hotfix ou versão de correção.
3. Regras críticas no servidor; a interface apenas inicia ações.
4. ERPNext para Cliente, Fatura, Recebimento e Projeto; DocTypes próprios para a experiência do escritório.
5. Conta operacional isolada do Desk administrativo.
6. Escritas idempotentes sempre que uma ação pode ser repetida.
7. Sem `MutationObserver`, `setInterval` ou reescrita global do DOM.

## Fluxo e relacionamentos

`Contato Andressa` → `Proposta Andressa` → `Contrato Andressa` → `Customer` → `Sales Invoice` da entrada → `Payment Entry` parcial ou total → `Project`.

- Proposta mantém o Contato e o Contrato resultante.
- Contrato mantém Proposta, Contato, Cliente, Fatura e Projeto.
- Payment Entry referencia a Sales Invoice criada para a entrada.
- Projeto só é criado quando o `outstanding_amount` da fatura chega a zero.

## Imutabilidade

Depois que `signed_on` é preenchido, o controlador do Contrato compara a versão anterior e bloqueia mudanças em identificação, endereço, datas, valores e grade de parcelas. Campos derivados de recebimento, lembrete, Cliente, Fatura e Projeto podem ser atualizados pelas APIs do fluxo.

## Perfis

- **Andressa Operacional:** navegação enxuta e somente os DocTypes/telas necessários.
- **System Manager/Administrator:** administração técnica completa.

## Isolamento

- Projeto Compose: `andressa_v1`.
- Site: `andressa-v1.localhost`.
- Porta: `8091`.
- Volumes: prefixados automaticamente por `andressa_v1`.
- A instalação anterior em `andressa.localhost:8081` não é referenciada.

## Integrações opcionais

O Single DocType `Integracoes Andressa` guarda flags e credenciais para Immich, Postiz e n8n. Todos começam desativados. A V1.0 não dispara integrações; os campos formam um ponto de extensão futuro sem aumentar o fluxo inicial.
