"""Chargement des schémas JSON et validation (partagé par build, validate et les tests)."""

import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def registry() -> Registry:
    resources = []
    for f in SCHEMAS.glob("*.schema.json"):
        schema = load_json(f)
        resources.append((schema["$id"], Resource.from_contents(schema)))
    return Registry().with_resources(resources)


@lru_cache(maxsize=None)
def validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(
        load_json(SCHEMAS / f"{name}.schema.json"),
        registry=registry(),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


def errors(name: str, data) -> list[str]:
    """Messages d'erreur lisibles, préfixés par le chemin dans la donnée."""
    out = []
    for e in sorted(validator(name).iter_errors(data), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in e.path) or "(racine)"
        out.append(f"{where} : {e.message}")
    return out
