# Consolidação 1.1.3 — 2026-12-09

## O que mudou

Somente o teste de tela mudou; o aplicativo não mudou.

No teste "Criar proposta salva rascunho vazio e reutiliza a proposta"
(`tests/ui/specs/operational.spec.js`), a verificação de sobreposição de
campos do formulário da proposta passou a ser diagnóstica:

- Ela coleta os mesmos elementos `.form-layout .frappe-control` visíveis
  de antes.
- Identifica cada elemento pelo `data-fieldname` do ancestral mais próximo
  (ou pela classe, se não houver `data-fieldname`).
- Calcula a sobreposição em px nos dois eixos, com o mesmo critério de
  antes: mais de 4 px em ambos os eixos.
- Imprime no log do teste:

  ```
  ASA-DIAGNOSTICO sobreposicoes: ["campoA x campoB (sobreposicao NxMpx)", ...]
  ```

- E continua falhando quando há sobreposição
  (`expect(overlappingPairs).toEqual([])`), mas agora a lista de pares
  aparece no erro do Playwright e no log, mostrando exatamente quais
  campos se sobrepõem.

## Por quê

Na 1.1.2, 5 dos 6 testes de tela passaram. O único que falhou foi o de
criar proposta, na verificação de sobreposição (linha 131), sem dizer
quais campos estavam sobrepostos. A verificação manual no navegador, com
o console, não reproduziu a sobreposição — nenhum par foi encontrado no
formulário aberto na mão. Em vez de adivinhar qual campo é, o teste
agora diz os nomes.

## O que NÃO mudou

- Nenhum arquivo do aplicativo foi alterado: nem DocTypes, nem
  JavaScript do formulário, nem CSS, nem APIs.
- Nenhuma outra linha do teste de criar proposta foi alterada
  (preenchimento de valor total e parcelas, geração de PDF, etc.).
- Nenhum outro teste foi alterado.

## Próximo passo (na máquina do usuário)

1. Fazer backup: `.\backup.ps1` na pasta da instalação.
2. Mudar o `.env` da instalação para `CUSTOM_TAG=1.1.3`.
3. Extrair este ZIP numa pasta temporária (sem `.env` lá dentro) e rodar
   `.\install.ps1` de dentro dela. Se o PowerShell bloquear o script,
   rodar antes `Unblock-File -Path .\install.ps1`.
4. Quando o teste de criar proposta rodar, procurar no log a linha
   `ASA-DIAGNOSTICO sobreposicoes:` e enviar o trecho ao Muse — é ela
   que revela quais campos se sobrepõem.

## Histórico

- `CONSOLIDACAO-1.1.1.md`: baseline consolidada 1.1.1.
- `CONSOLIDACAO-1.1.2.md`: correções dos testes de tela (Recebimentos e
  campo de parcelas) na 1.1.2.
