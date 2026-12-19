#!/usr/bin/env python3
"""Hook PostToolUse : contrôle rapide d'un fichier modifié dans content/<langue>/.

1. Refuse les caractères interdits du cours (forbidden_characters de content/<langue>/langue.yaml ;
   roumain : ş ţ Ş Ţ à cédille, il faut ș ț Ș Ț à virgule).
2. Si pipeline/validate.py existe, le lance sur ce cours (--quick --lang <langue>).

Code de sortie 2 = problème signalé à Claude, qui doit corriger.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

# Repli si langue.yaml est illisible ou si PyYAML manque : les cédilles roumaines.
CEDILLA = {"\u015f": "ș", "\u0163": "ț", "\u015e": "Ș", "\u0162": "Ț"}
TEXT_SUFFIXES = {".json", ".yaml", ".yml", ".md", ".txt", ".csv", ".tsv"}


def project_dir() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])


def forbidden_characters(course_dir: Path) -> dict[str, str]:
    path = course_dir / "langue.yaml"
    if not path.is_file():
        return CEDILLA
    try:
        import yaml

        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return dict(data.get("forbidden_characters") or {})
    except Exception:  # noqa: BLE001 (le hook ne doit pas casser la session)
        return CEDILLA


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = payload.get("tool_input") or {}
    raw = tool_input.get("file_path") or (payload.get("tool_response") or {}).get("filePath") or ""
    if not raw:
        return 0
    root = project_dir()
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    try:
        rel = path.resolve().relative_to((root / "content").resolve())
    except ValueError:
        return 0  # fichier hors de content/
    if path.suffix.lower() not in TEXT_SUFFIXES or not path.is_file():
        return 0

    course = rel.parts[0] if len(rel.parts) > 1 else None
    forbidden = forbidden_characters(root / "content" / course) if course else CEDILLA
    problems = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for bad, good in forbidden.items():
            if bad in line:
                problems.append(f"content/{rel}:{lineno}: « {bad} » interdit dans ce cours, remplacer par « {good} ».")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 2

    validator = root / "pipeline" / "validate.py"
    if validator.is_file() and course and (root / "content" / course / "langue.yaml").is_file():
        result = subprocess.run(
            [sys.executable, str(validator), "--quick", str(path), "--lang", course],
            cwd=root, capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            print((result.stdout + result.stderr).strip() or "validate.py a échoué.", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
