#!/usr/bin/env python3
"""Lexiques de référence des cours (un par langue qui en a un, voir pipeline/langs/).

  python3 pipeline/lexicon.py --fetch            télécharge les lexiques de tous les cours
  python3 pipeline/lexicon.py --fetch --lang ro  seulement celui du roumain
  python3 pipeline/lexicon.py --lang ro casă     vérifie des formes

Les fichiers téléchargés vont dans pipeline/cache/lexicon/<langue>/ (non commité).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
from build import BuildError, course_dirs  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Lexiques de référence")
    parser.add_argument("--fetch", action="store_true", help="télécharger les sources")
    parser.add_argument("--lang", help="un seul cours (ex. ro)")
    parser.add_argument("formes", nargs="*", help="formes à vérifier (avec --lang)")
    args = parser.parse_args()
    try:
        codes = [d.name for d in course_dirs(only=args.lang)]
    except BuildError as e:
        print(e, file=sys.stderr)
        return 1
    if args.fetch:
        for code in codes:
            lang = langs.load(code)
            if not lang.SPECIFIC:
                print(f"[{code}] pas de lexique de référence (pipeline/langs/{code}/ à écrire)")
                continue
            where = lang.fetch_lexicon()
            print(f"[{code}] lexique téléchargé dans {where}" if where else f"[{code}] pas de lexique de référence")
    if args.formes:
        if len(codes) != 1:
            print("Préciser --lang pour vérifier des formes.", file=sys.stderr)
            return 1
        lex = langs.load(codes[0]).load_lexicon()
        if lex is None:
            print("Lexique absent : lancer d'abord --fetch", file=sys.stderr)
            return 1
        for f in args.formes:
            c = lex.check(f)
            print(f"{f} : {'existe' if c.exists else 'INCONNU'}, mot de base : {c.lemma or '?'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
