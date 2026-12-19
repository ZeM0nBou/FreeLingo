#!/usr/bin/env python3
"""Construit les bundles de contenu lus par l'appli : un fichier par cours, plus un index.

- content/<langue>/ (YAML) → app/public/content/<langue>.json ;
- app/public/content/index.json liste les cours (langue, nom, langue source, version) ;
- valide chaque élément avec les schémas ;
- refuse les caractères interdits du cours (roumain : ş/ţ à cédille) et les ids en double ;
- ne publie que les exercices au statut « valide », sans leurs données de relecture.

La validation linguistique complète (lexique, accords, règle visée) est l'objet de validate.py.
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

BUNDLE_SCHEMA_VERSION = 2
CONTENT_ROOT = ROOT / "content"
OUT_DIR = ROOT / "app" / "public" / "content"


class BuildError(Exception):
    pass


def load_yaml(path: Path):
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def course_dirs(root: Path = CONTENT_ROOT, only: str | None = None) -> list[Path]:
    """Dossiers de cours : content/<langue>/ avec un langue.yaml."""
    dirs = sorted(p.parent for p in root.glob("*/langue.yaml"))
    if only:
        dirs = [d for d in dirs if d.name == only]
        if not dirs:
            raise BuildError(f"cours « {only} » introuvable (content/{only}/langue.yaml)")
    return dirs


def load_content(course_dir: Path) -> dict:
    course = load_yaml(course_dir / "langue.yaml") if (course_dir / "langue.yaml").is_file() else None
    rules = [load_yaml(p) for p in sorted((course_dir / "rules").glob("*.yaml"))]
    words = load_yaml(course_dir / "words.yaml") or [] if (course_dir / "words.yaml").is_file() else []
    glossary = load_yaml(course_dir / "glossaire.yaml") or [] if (course_dir / "glossaire.yaml").is_file() else []
    exercises = []
    for p in sorted((course_dir / "exercises").glob("*.yaml")):
        exercises.extend(load_yaml(p) or [])
    registry_path = course_dir / "registre_ids.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else None
    return {"course": course, "dir": course_dir.name, "rules": rules, "words": words, "glossary": glossary,
            "exercises": exercises, "registry": registry}


def check_registry(content: dict) -> list[str]:
    """Chaque id du contenu doit figurer dans registre_ids.json ; un id retiré ne revient pas."""
    reg = content.get("registry")
    if reg is None:
        return [f"content/{content.get('dir', '?')}/registre_ids.json introuvable"]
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
    course = content.get("course")
    if course is None:
        return [f"content/{content.get('dir', '?')}/langue.yaml introuvable"]
    problems += [f"langue.yaml : {m}" for m in errors("course", course)]
    if content.get("dir") and course.get("language") != content["dir"]:
        problems.append(f"langue.yaml : language « {course.get('language')} » ≠ nom du dossier « {content['dir']} »")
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
    text = json.dumps({k: content[k] for k in kinds}, ensure_ascii=False)
    for bad, good in (course.get("forbidden_characters") or {}).items():
        if bad in text:
            problems.append(f"caractère interdit « {bad} » trouvé : utiliser « {good} »")
    return problems


def make_bundle(content: dict, now: datetime | None = None) -> dict:
    exercises = []
    for ex in content["exercises"]:
        if ex["status"] != "valide":
            continue
        ex = copy.deepcopy(ex)
        ex.pop("review", None)
        exercises.append(ex)
    course = content["course"]
    body = {
        "course": course,
        "rules": sorted(content["rules"], key=lambda r: r["order"]),
        "words": content["words"],
        "exercises": exercises,
        "glossary": content["glossary"],
    }
    retired = (content.get("registry") or {}).get("retired_exercise_ids", [])
    digest = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    now = now or datetime.now(timezone.utc)
    return {
        "format": "freelingo-content",
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "language": course["language"],
        "content_version": digest,
        "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        **body,
        "retired_exercise_ids": retired,
    }


def build_course(course_dir: Path, out_dir: Path) -> dict:
    content = load_content(course_dir)
    problems = check(content)
    if problems:
        raise BuildError("\n".join(f"[{course_dir.name}] {p}" for p in problems))
    bundle = make_bundle(content)
    problems = errors("content-bundle", bundle)
    if problems:
        raise BuildError("\n".join(f"[{course_dir.name}] {p}" for p in problems))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{bundle['language']}.json").write_text(json.dumps(bundle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return bundle


def make_index(bundles: list[dict]) -> dict:
    return {
        "format": "freelingo-courses",
        "schema_version": 1,
        "courses": [
            {
                "language": b["language"],
                "source_language": b["course"]["source_language"],
                "name": b["course"]["name"],
                "content_version": b["content_version"],
                "file": f"{b['language']}.json",
            }
            for b in sorted(bundles, key=lambda b: b["course"]["name"])
        ],
    }


def build(content_root: Path = CONTENT_ROOT, out_dir: Path = OUT_DIR) -> list[dict]:
    """Construit tous les cours. Un cours sans aucun exercice publié est construit mais pas listé dans l'index."""
    bundles = [build_course(d, out_dir) for d in course_dirs(content_root)]
    listed = [b for b in bundles if b["exercises"]]
    index = make_index(listed)
    problems = errors("courses-index", index)
    if problems:
        raise BuildError("\n".join(problems))
    (out_dir / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return bundles


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--content", type=Path, default=CONTENT_ROOT, help="dossier qui contient un sous-dossier par langue")
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="dossier de sortie (un .json par cours + index.json)")
    args = parser.parse_args()
    try:
        bundles = build(args.content, args.out)
    except BuildError as e:
        print(f"Échec de la construction :\n{e}", file=sys.stderr)
        return 1
    for b in bundles:
        total = len(load_content(args.content / b["language"])["exercises"])
        print(
            f"OK [{b['language']}] {b['course']['name']} : {len(b['rules'])} règle(s), {len(b['words'])} mot(s), "
            f"{len(b['exercises'])} exercice(s) publiés sur {total}, version {b['content_version']}."
            + ("" if b["exercises"] else " (pas encore dans l'appli : aucun exercice publié)")
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
