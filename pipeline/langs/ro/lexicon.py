#!/usr/bin/env python3
"""Lexique de référence du roumain, pour vérifier les mots du contenu.

Deux sources libres, téléchargées une fois dans pipeline/cache/lexicon/ro/ (non commité) :

1. **rospell** (dictionnaire orthographique Hunspell de LibreOffice et Firefox),
   paquet npm « dictionary-ro ». Il dit si une forme existe en roumain.
2. **Table de lemmes de spaCy** (paquet PyPI « spacy-lookups-data », licence MIT).
   Elle relie une forme fléchie à son mot de base : băieții → băiat, meargă → merge.

Les fichiers téléchargés sont vérifiés par leur empreinte SHA-256 : si une source change,
le téléchargement est refusé plutôt que d'utiliser des données inconnues.

Usage : python3 pipeline/lexicon.py --fetch   (ou --lang ro pour ce seul cours)
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "pipeline" / "cache" / "lexicon" / "ro"

SOURCES = {
    "rospell": {
        "description": "Dictionnaire orthographique roumain rospell (Hunspell), paquet npm dictionary-ro 3.0.0",
        "licence": "GPL-2.0 OU LGPL-2.1 OU MPL-1.1",
        "url": "https://registry.npmjs.org/dictionary-ro/-/dictionary-ro-3.0.0.tgz",
        "sha256": "8ba62190dd452deecb25357873d4c69d17731a6bd17adfe8577023c2029047e0",
    },
    "lemmes": {
        "description": "Table de lemmes roumains de spaCy, paquet PyPI spacy-lookups-data 1.0.5",
        "licence": "MIT",
        "url": "https://files.pythonhosted.org/packages/9f/9e/"
        "dae3acaacc7cbe8140acb181e09b9920f8b3ee81d2f1cd838d160c78f0c2/"
        "spacy_lookups_data-1.0.5-py2.py3-none-any.whl",
        "sha256": "466f21f087e4144bc93800679437ec5a17be7d0888734b1ba880b3ecb0978bc6",
    },
}

AFF, DIC, LEMMAS, INFO = "ro.aff", "ro.dic", "ro_lemmes.json.gz", "sources.json"


class LexiconError(Exception):
    pass


def _download(url: str, sha256: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as r:  # noqa: S310 (URL fixe)
        data = r.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        raise LexiconError(f"empreinte inattendue pour {url} : {digest}")
    return data


def fetch(cache: Path = CACHE) -> Path:
    """Télécharge et extrait les deux sources dans `cache`."""
    cache.mkdir(parents=True, exist_ok=True)

    src = SOURCES["rospell"]
    with tarfile.open(fileobj=io.BytesIO(_download(src["url"], src["sha256"])), mode="r:gz") as tar:
        for name, out in (("package/index.aff", AFF), ("package/index.dic", DIC)):
            member = tar.extractfile(name)
            if member is None:
                raise LexiconError(f"{name} absent de l'archive rospell")
            (cache / out).write_bytes(member.read())

    src = SOURCES["lemmes"]
    with zipfile.ZipFile(io.BytesIO(_download(src["url"], src["sha256"]))) as whl:
        (cache / LEMMAS).write_bytes(whl.read("spacy_lookups_data/data/ro_lemma_lookup.json.gz"))

    info = {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": SOURCES,
    }
    (cache / INFO).write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return cache


@dataclass
class FormCheck:
    form: str
    exists: bool
    lemma: str | None  # mot de base selon la table, None si la forme n'y est pas


class Lexicon:
    """Interroge les deux sources. `spell` et `lemmas` sont injectables pour les tests."""

    def __init__(self, spell, lemmas: dict[str, str], info: dict | None = None):
        self._spell = spell  # objet avec .lookup(mot) -> bool
        self._lemmas = lemmas
        self.info = info or {}
        self._cache: dict[str, bool] = {}

    @classmethod
    def load(cls, cache: Path = CACHE) -> "Lexicon | None":
        """None si le lexique n'a pas été téléchargé (le contrôle sera alors « non_fait »)."""
        if not all((cache / f).is_file() for f in (AFF, DIC, LEMMAS)):
            return None
        from spylls.hunspell import Dictionary

        spell = Dictionary.from_files(str(cache / "ro"))
        with gzip.open(cache / LEMMAS, "rt", encoding="utf-8") as f:
            lemmas = json.load(f)
        info = json.loads((cache / INFO).read_text(encoding="utf-8")) if (cache / INFO).is_file() else {}
        return cls(spell, lemmas, info)

    def exists(self, form: str) -> bool:
        if form not in self._cache:
            self._cache[form] = bool(self._spell.lookup(form)) or bool(self._spell.lookup(form.lower()))
        return self._cache[form]

    def lemma(self, form: str) -> str | None:
        return self._lemmas.get(form) or self._lemmas.get(form.lower())

    def check(self, form: str) -> FormCheck:
        return FormCheck(form, self.exists(form), self.lemma(form))


def main() -> int:
    parser = argparse.ArgumentParser(description="Lexique de référence du roumain")
    parser.add_argument("--fetch", action="store_true", help="télécharger les sources")
    parser.add_argument("formes", nargs="*", help="formes à vérifier")
    args = parser.parse_args()
    if args.fetch:
        print(f"Lexique téléchargé dans {fetch()}")
    if args.formes:
        lex = Lexicon.load()
        if lex is None:
            print("Lexique absent : lancer d'abord --fetch", file=sys.stderr)
            return 1
        for f in args.formes:
            c = lex.check(f)
            print(f"{f} : {'existe' if c.exists else 'INCONNU'}, mot de base : {c.lemma or '?'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
