# Consolidação 1.2.1 — 2026-12-09

## O que foi corrigido

### 1. Painel do dia não carregava

**Causa raiz (dupla):**
- A página nova foi criada com diretório e arquivo com hífen
  (`page/andressa-painel-dia/andressa-painel-dia.js`), enquanto todas as
  páginas existentes usam underscore (`andressa_clientes`, `andressa_inicio`,
  `andressa_recebimentos`). O Frappe não encontrava o JS da página — por
  isso o teste falhava com `.asa-shell` não encontrado e sem nenhum
  `pageerror` no console.
- Além disso, faltava a entrada da página no `page_js` do `hooks.py`: as
  três páginas existentes têm entrada lá, e sem ela o JS da página nunca é
  carregado, mesmo com o caminho certo.

**Correção:**
- Diretório renomeado para `andressa_painel_dia`, JS para
  `andressa_painel_dia.js` e JSON para `andressa_painel_dia.json` (conteúdo
  idêntico; `name` e `page_name` dentro do JSON continuam
  `andressa-painel-dia`, com hífen, como nas páginas existentes).
- Entrada adicionada no `page_js` do `hooks.py`:
  `"andressa-painel-dia": "andressa_studio/page/andressa_painel_dia/andressa_painel_dia.js"`.
- Rotas (`/app/andressa-painel-dia`), nomes de Page e referências no menu
  continuam com hífen — só caminhos de arquivo usam underscore.

### 2. Briefing e Necessidades devem vir pré-preenchidos

- `client_needs` (Necessidades e expectativas) nunca era preenchido por
  lugar nenhum do sistema — sempre nascia vazio.
- `briefing` só era copiado das Observações do contato no `before_insert`.
- Agora: `create_proposal` (`api/commercial.py`) copia as Observações do
  contato para `briefing` e `client_needs`; o `before_insert` do controlador
  faz o mesmo; e um novo `before_save` preenche os dois a partir das
  Observações do contato **somente quando a proposta é rascunho e o campo
  está vazio — nunca sobrescreve texto já digitado**.
- Isso corrige também a proposta ASA-PROP-2026-00001 já existente: basta
  abrir e clicar em Salvar (com as Observações do contato preenchidas) que
  os campos vazios são preenchidos.
- Limite conhecido: se as Observações do contato estiverem vazias, não há
  o que copiar — o briefing precisa ser registrado no contato ou na
  proposta. Nenhuma outra regra foi alterada (parcelamento, contrato,
  aceite, escopo).

## Versão

1.2.1 alinhada em `VERSION`, `manifest.json`, `pyproject.toml`, `setup.py`,
`hooks.py`, `__init__.py`, `install.ps1` (incluindo o estado gravado no fim)
e no smoke test. Hashes de `manifest.json` e `SHA256SUMS.txt` regenerados.

## Próximo passo (na máquina do usuário)

1. Backup com `.\backup.ps1` na pasta da instalação.
2. **Mudar o `.env` para `CUSTOM_TAG=1.2.1` antes de instalar.** Atenção:
   na instalação da 1.2.0 o `.env` não foi mudado e a imagem ficou com a
   tag 1.1.4, embora o código instalado fosse o 1.2.0 (o smoke test mostrou
   `"version": "1.2.0"`, que vem do código, não da tag). Desta vez, conferir
   no log do build a linha `naming to ... andressa-souza-arquiteta:1.2.1`.
3. Extrair o ZIP numa pasta temporária e rodar `.\install.ps1` de lá
   (desbloquear o script antes, se o Windows bloquear:
   `Unblock-File -Path .\install.ps1`).
4. Esperado: smoke test com `"version": "1.2.1"` e 4 páginas, e **7 testes
   de tela passando** (6 existentes + Painel do dia).
5. Depois, abrir a proposta ASA-PROP-2026-00001, clicar em Salvar e
   conferir Briefing e Necessidades preenchidos (se as Observações do
   contato tiverem conteúdo), e gerar o PDF novamente.
