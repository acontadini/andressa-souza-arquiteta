import json
import re
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app/andressa_studio/andressa_studio"


def test_all_json_files_are_valid():
    for path in ROOT.rglob("*.json"):
        if path.name == ".install-state.json":
            continue
        json.loads(path.read_text(encoding="utf-8"))


def test_no_legacy_hotfixes_or_global_observers():
    files = [p.name for p in APP.rglob("*.js")]
    assert not any("hotfix" in name or re.search(r"v0\d+", name) for name in files)
    source = (APP / "public/js/andressa_app.js").read_text(encoding="utf-8")
    assert "MutationObserver" not in source
    assert "setInterval" not in source


def test_exact_operational_navigation():
    source = (APP / "public/js/andressa_app.js").read_text(encoding="utf-8")
    for label in ("Contatos", "Propostas", "Contratos", "Clientes", "Projetos", "Tarefas", "Agenda", "Recebimentos", "Contas a pagar", "Banco de conteúdo", "Publicações"):
        assert f'"{label}"' in source
    finance = re.search(r'\["FINANCEIRO", \[(.*?)\]\]', source).group(1)
    assert finance.count('"Recebimentos"') == 1
    assert finance.count('"Contas a pagar"') == 1
    assert '"Receitas"' not in finance and '"Despesas"' not in finance


def test_monochrome_brand_palette():
    css = (APP / "public/css/andressa.css").read_text(encoding="utf-8").lower()
    forbidden = ("#193f35", "#d18b68", "#c8946d", "terracotta", "beige")
    assert not any(value in css for value in forbidden)
    assert "--asa-black:#111" in css


def test_contract_controller_enforces_immutability():
    source = (APP / "andressa_studio/doctype/contrato_andressa/contrato_andressa.py").read_text(encoding="utf-8")
    assert "IMMUTABLE_AFTER_SIGNATURE" in source
    assert "Contrato assinado é imutável" in source


def test_project_gate_checks_zero_balance():
    source = (APP / "api/financial.py").read_text(encoding="utf-8")
    assert "O projeto só pode ser iniciado após a quitação integral da entrada" in source
    assert 'state["balance"] > 0' in source


def test_isolated_compose_identity():
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "andressa_v1" in env
    assert "andressa-v1.localhost" in env
    assert "HTTP_PORT=8091" in env
    assert "down -v" not in compose


def test_proposal_scope_matches_the_approved_service_list():
    source = (APP / "andressa_studio/doctype/proposta_andressa/proposta_andressa.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    scopes = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in ("DEFAULT_SCOPE", "LEGACY_DEFAULT_SCOPE")
    }
    assert scopes["DEFAULT_SCOPE"] == (
        "Levantamento e briefing", "Estudo preliminar", "Projeto arquitetônico",
        "Imagens em 3D de fachada externa", "Imagens em 3D dos ambientes selecionados",
        "Pontos elétricos", "Pontos hidráulicos", "Projeto hidrossanitário",
        "Escolha de pisos e revestimentos",
        "Escolha de texturas e tecidos: cortinas, papel de parede, tapetes etc.",
        "Projeto executivo de marcenaria", "Detalhamento e entrega",
    )


def test_old_scope_migration_is_limited_to_unselected_drafts():
    provision = (APP / "setup/provision.py").read_text(encoding="utf-8")
    migration = provision.split("def _migrate_unselected_draft_scopes():", 1)[1].split("\ndef after_install", 1)[0]
    assert 'filters={"status": "Rascunho"}' in migration
    assert "proposal.contract or any(row.included for row in proposal.scope)" in migration
    assert "current_scope != LEGACY_DEFAULT_SCOPE" in migration


def test_recovered_proposal_template_is_monochrome_and_uses_official_brand():
    template = (APP / "templates/print_formats/proposta_andressa.html").read_text(encoding="utf-8")
    lowered = template.lower()
    assert "andressa studio" not in lowered
    assert "andressa souza arquiteta" in lowered
    for forbidden in ("#1d3029", "#20342d", "#20322c", "#f7f2ea", "#eeeae3", "#edf2ec", "#a27c57", "#b98f68", "#d8b895", "#6f4930", "#b69470", "terracotta", "beige"):
        assert forbidden not in lowered
    for legacy in ("Planta arquitetônica", "Marcenaria planejada", "Pontos elétricos e hidráulicos"):
        assert legacy not in template
    proposal_img_dir = APP / "public/images/proposal"
    for filename in ("logo.png", "logo-light.png", "andressa-1.png", "andressa-2.png", "andressa-3.png", "portfolio-1.png", "portfolio-2.png", "portfolio-3.png"):
        assert (proposal_img_dir / filename).is_file(), filename
