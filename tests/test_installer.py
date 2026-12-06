import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS_SCRIPTS = [ROOT / name for name in ("install.ps1", "verify.ps1", "backup.ps1", "rollback.ps1")]


def text(path):
    return path.read_text(encoding="utf-8-sig")


def test_no_reserved_args_parameter_or_variable():
    for path in PS_SCRIPTS:
        source = text(path)
        assert not re.search(r"\[string\[\]\]\s*\$Args\b", source, re.I), path
        assert not re.search(r"(?<![A-Za-z])\$args\s*=", source, re.I), path


def test_compose_argument_contract_is_explicit():
    for path in PS_SCRIPTS:
        source = text(path)
        assert "[string[]]$ComposeArguments" in source
        assert "@('compose','--project-name','andressa_v1') + $ComposeArguments" in source
        assert "& docker @DockerArguments" in source
    install = text(ROOT / "install.ps1")
    expected = [
        "@('build','--pull')",
        "@('up','-d','db','redis-cache','redis-queue')",
        "@('run','--rm','configurator')",
        "@('run','--rm','create-site')",
        "@('up','-d','backend','websocket','queue-short','queue-long','scheduler','frontend')",
    ]
    for command in expected:
        assert f"-ComposeArguments {command}" in install


def test_package_never_deletes_volumes_or_data():
    forbidden = ("down -v", "--volumes", "docker volume rm", "docker volume prune", "remove-item .env")
    for path in PS_SCRIPTS:
        source = text(path).lower()
        assert not any(token in source for token in forbidden), path
    install = text(ROOT / "install.ps1").lower()
    assert "@('down','--remove-orphans')" in install
    assert "'.env','backups','artifacts','.install-state.json'" in install


def test_one_line_command_uses_corrected_archive():
    guide = (ROOT / "INSTALAR-UMA-LINHA.txt").read_text(encoding="utf-8")
    assert "andressa-souza-arquiteta-v1.0-corrigido.zip" in guide
    assert "Expand-Archive -LiteralPath $zip" in guide
    assert 'install.ps1"' in guide
