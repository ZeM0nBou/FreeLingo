#!/usr/bin/env python3
"""Construit le bundle de contenu lu par l'appli : app/public/content/content.json.

- lit content/ (YAML) ;
- valide chaque élément avec les schémas ;
- refuse les ș/ț à cédille et les ids en double ;
- ne publie que les exercices au statut « valide », sans leurs données de relecture.

La validation linguistique complète (lexique, accords, règle visée) est l'objet de validate.py (étape 3).
"""

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schemas_util import ROOT, errors  # noqa: E402

BUNDLE_SCHEMA_VERSION = 1
CEDILLA = "\u015f\u0163\u015e\u0162"


class BuildError(Exception):
    pass


def load_yaml(path: Path):
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_content(content_dir: Path) -> dict:
    rules = [load_yaml(p) for p in sorted((content_dir / "rules").glob("*.yaml"))]
    words = load_yaml(content_dir / "words.yaml") or []
    glossary = load_yaml(content_dir / "glossaire.yaml") or []
    exercises = []
    for p in sorted((content_dir / "exercises").glob("*.yaml")):
        exercises.extend(load_yaml(p) or [])
    registry_path = content_dir / "registre_ids.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else None
    return {"rules": rules, "words": words, "glossary": glossary, "exercises": exercises, "registry": registry}


def check_registry(content: dict, language: str = "ro") -> list[str]:
    """Chaque id du contenu doit figurer dans content/registre_ids.json ; un id retiré ne revient pas."""
    registry = content.get("registry")
    if registry is None:
        return ["content/registre_ids.json introuvable"]
    reg = registry.get(language, {})
    problems = []
    for key in ("rules", "words", "exercises"):
        known = set(reg.get(key, []))
        for item in content[key]:
            if item.get("id") not in known:
                problems.append(f"{key} {item.get('id')} : id absent de registre_ids.json")
    retired = set(reg.get("retired_exercise_ids", []))
    for ex in content["exercises"]:
        if ex.get("id") in retired and ex.get("status") != "rejete":
            problems.append(f"exercises {ex['id']} : id retiré, il ne peut pas être réutilisé")
    return problems


def check(content: dict) -> list[str]:
    problems = []
    kinds = {"rules": "rule", "words": "word", "glossary": "glossary", "exercises": "exercise"}
    for key, schema in kinds.items():
        seen = set()
        for item in content[key]:
            ident = item.get("id", "?") if isinstance(item, dict) else "?"
            for msg in errors(schema, item):
                problems.append(f"{key} {ident} : {msg}")
            if ident in seen:
                problems.append(f"{key} {ident} : id en double")
            seen.add(ident)
    problems.extend(check_registry(content))
    text = json.dumps({k: v for k, v in content.items() if k != "registry"}, ensure_ascii=False)
    for ch in CEDILLA:
        if ch in text:
            problems.append(f"caractère à cédille « {ch} » trouvé : utiliser ș/ț à virgule")
    return problems


def make_bundle(content: dict, language: str = "ro", now: datetime | None = None) -> dict:
    exercises = []
    for ex in content["exercises"]:
        if ex["status"] != "valide":
            continue
        ex = copy.deepcopy(ex)
        ex.pop("review", None)
        exercises.append(ex)
    body = {
        "rules": sorted(content["rules"], key=lambda r: r["order"]),
        "words": content["words"],
        "exercises": exercises,
        "glossary": content["glossary"],
    }
    retired = (content.get("registry") or {}).get(language, {}).get("retired_exercise_ids", [])
    digest = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    now = now or datetime.now(timezone.utc)
    return {
        "format": "freelingo-content",
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "language": language,
        "content_version": digest,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        **body,
        "retired_exercise_ids": retired,
    }


def build(content_dir: Path, out: Path) -> dict:
    content = load_content(content_dir)
    problems = check(content)
    if problems:
        raise BuildError("\n".join(problems))
    bundle = make_bundle(content)
    problems = errors("content-bundle", bundle)
    if problems:
        raise BuildError("\n".join(problems))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bundle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return bundle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--content", type=Path, default=ROOT / "content")
    parser.add_argument("--out", type=Path, default=ROOT / "app" / "public" / "content" / "content.json")
    args = parser.parse_args()
    try:
        bundle = build(args.content, args.out)
    except BuildError as e:
        print(f"Échec de la construction :\n{e}", file=sys.stderr)
        return 1
    total = len(load_content(args.content)["exercises"])
    print(
        f"OK : {len(bundle['rules'])} règle(s), {len(bundle['words'])} mot(s), "
        f"{len(bundle['exercises'])} exercice(s) publiés sur {total}, version {bundle['content_version']}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
