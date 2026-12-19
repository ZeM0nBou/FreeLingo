"""Tests des hooks Claude Code (.claude/hooks)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"


def run_hook(name: str, payload: dict, project_dir: Path = ROOT) -> subprocess.CompletedProcess:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project_dir)}
    return subprocess.run(
        [sys.executable, str(HOOKS / name)],
        input=json.dumps(payload), capture_output=True, text=True, env=env, timeout=30,
    )


# --- protect_env.py ---------------------------------------------------------


@pytest.mark.parametrize("tool", ["Read", "Edit", "Write"])
@pytest.mark.parametrize("path", ["/x/.env", ".env", "/x/.env.local"])
def test_env_files_are_blocked(tool, path):
    assert run_hook("protect_env.py", {"tool_name": tool, "tool_input": {"file_path": path}}).returncode == 2


@pytest.mark.parametrize("path", ["/x/.env.example", "/x/app/src/env.ts", "/x/README.md"])
def test_other_files_are_allowed(path):
    assert run_hook("protect_env.py", {"tool_name": "Read", "tool_input": {"file_path": path}}).returncode == 0


@pytest.mark.parametrize("command", ["cat .env", "git add .env", "cp ./.env /tmp/x", "grep KEY .env.local", "source .env"])
def test_bash_touching_env_is_blocked(command):
    assert run_hook("protect_env.py", {"tool_name": "Bash", "tool_input": {"command": command}}).returncode == 2


@pytest.mark.parametrize(
    "command",
    ["cat .env.example", "node -e 'console.log(process.env.HOME)'", "python3 pipeline/build.py", "ls -la"],
)
def test_harmless_bash_is_allowed(command):
    assert run_hook("protect_env.py", {"tool_name": "Bash", "tool_input": {"command": command}}).returncode == 0


# --- check_content.py -------------------------------------------------------


@pytest.fixture
def project(tmp_path):
    (tmp_path / "content" / "ro").mkdir(parents=True)
    (tmp_path / "content" / "ro" / "langue.yaml").write_text(
        "language: ro\nforbidden_characters: {ş: ș, ţ: ț, Ş: Ș, Ţ: Ț}\n", encoding="utf-8")
    (tmp_path / "content" / "es").mkdir()
    (tmp_path / "content" / "es" / "langue.yaml").write_text("language: es\n", encoding="utf-8")
    return tmp_path


def write_payload(path: Path) -> dict:
    return {"tool_name": "Write", "tool_input": {"file_path": str(path)}}


@pytest.mark.parametrize("bad", ["ş", "ţ", "Ş", "Ţ"])
def test_cedilla_in_content_is_rejected(project, bad):
    f = project / "content" / "ro" / "x.yaml"
    f.write_text(f"target: 'a{bad}a'\n", encoding="utf-8")
    result = run_hook("check_content.py", write_payload(f), project)
    assert result.returncode == 2
    assert "interdit" in result.stderr


def test_caracteres_interdits_propres_a_chaque_cours(project):
    # « ş » n'est interdit que dans le cours de roumain : un autre cours peut l'employer (turc…)
    f = project / "content" / "es" / "x.yaml"
    f.write_text("target: 'aşa'\n", encoding="utf-8")
    assert run_hook("check_content.py", write_payload(f), project).returncode == 0


def test_comma_below_is_accepted(project):
    f = project / "content" / "ro" / "x.yaml"
    f.write_text("target: 'Știu că ești aici.'\n", encoding="utf-8")
    assert run_hook("check_content.py", write_payload(f), project).returncode == 0


def test_files_outside_content_are_ignored(project):
    f = project / "notes.md"
    f.write_text("ştiu\n", encoding="utf-8")
    assert run_hook("check_content.py", write_payload(f), project).returncode == 0


def test_validator_failure_is_reported(project):
    (project / "pipeline").mkdir()
    (project / "pipeline" / "validate.py").write_text(
        "import sys\nprint('mot inconnu : xyz')\nsys.exit(1)\n", encoding="utf-8"
    )
    f = project / "content" / "ro" / "x.yaml"
    f.write_text("target: 'Știu.'\n", encoding="utf-8")
    result = run_hook("check_content.py", write_payload(f), project)
    assert result.returncode == 2
    assert "mot inconnu" in result.stderr
