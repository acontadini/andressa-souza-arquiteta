# Relat?rio de valida??o ? Andressa Souza Arquiteta V1.0

Data: 05/12/2026

## Resultado

A imagem foi reconstru?da e a instala??o V1.0 atualizada no projeto isolado `andressa_v1`. O site existente e sua base foram preservados durante a migra??o. Nenhuma a??o removeu volumes; a instala??o antiga `andressa-studio` continuou ativa.

O smoke test do Frappe passou: 6 DocTypes, 3 p?ginas e registros locais com 1 contato e 1 proposta; n?o h? contratos ou recebimentos de teste. A proposta existente foi criada para o contato `ASA-CONT-2026-00001`, permanece em Rascunho e n?o foi enviada nem aceita. O contato manteve a situa??o original.

## Testes

| Camada | Resultado | Verifica??o |
|---|---|---|
| Testes est?ticos e unit?rios | PASSOU | 15/15 fun??es dos testes Python existentes |
| JavaScript | PASSOU | `node --check` nos scripts da aplica??o e Playwright |
| PowerShell 5.1 | PASSOU | Parser em `install.ps1`, `verify.ps1`, `backup.ps1` e `rollback.ps1` |
| Compose | PASSOU | `docker compose --project-name andressa_v1 config --quiet` |
| Build e migra??o | PASSOU | Build Docker, migra??o e smoke test Frappe |
| Chromium real | PASSOU | 6/6 testes de UI, sem erros JavaScript |

O Chromium verificou Home em desktop e viewport m?vel, acesso ? Home desde Contatos, Propostas e Recebimentos, trilha contextual em telas operacionais, identidade visual/logomarca, campos da proposta, aus?ncia de sobreposi??o no formul?rio, bloqueio de envio sem valor/servi?o, preven??o de duplicidade e preserva??o da situa??o do contato.

## Altera??es funcionais

- O rascunho pode ser criado e mantido sem valor total; o envio exige total positivo e ao menos um servi?o selecionado.
- A a??o repetida no mesmo contato reutiliza o rascunho existente.
- A proposta mostra os dados dispon?veis do contato em um resumo somente leitura.
- A navega??o operacional mant?m caminho contextual e acesso ? Home. Foram ajustados espa?amento, rolagem, layout m?vel e r?tulos operacionais mais vis?veis; busca e notifica??es gen?ricas do Desk ficam ocultas nesse modo.

## Limita??es conhecidas

Algumas p?ginas padr?o do Frappe ainda podem conter r?tulos internos sem tradu??o espec?fica. Os fluxos operacionais cobertos pelo Chromium foram verificados em portugu?s; m?dulos gen?ricos fora deles n?o foram reescritos nem alterados no core.
