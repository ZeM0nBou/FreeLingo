#!/usr/bin/env python3
"""Relit le fichier de retours exporté par la page de relecture humaine.

- « À corriger » : review.human = a_corriger, la remarque est ajoutée aux notes, l'exercice repasse en `a_relire`.
- « Correct » : review.human = ok (le statut ne change pas : les autres contrôles décident).
- Si la phrase relue a changé depuis la relecture, le retour est ignoré et signalé.

Le cours est donné par le champ « language » du fichier (content/<langue>/).

Usage : python3 pipeline/apply_review.py retours.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schemas_util import ROOT, errors  # noqa: E402
from validate import dump_exercises  # noqa: E402


class ReviewError(Exception):
    pass


def apply(feedback: dict, content_dir: Path) -> list[str]:
    """content_dir : dossier du cours (content/<langue>/)."""
    problems = errors("review-feedback", feedback)
    if problems:
        raise ReviewError("fichier de retours invalide :\n" + "\n".join(problems))
    by_id = {it["exercise_id"]: it for it in feedback["items"]}
    date = feedback["exported_at"][:10]
    log = []
    found = set()
    for path in sorted((content_dir / "exercises").glob("*.yaml")):
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        changed = False
        for ex in items:
            fb = by_id.get(ex["id"])
            if fb is None:
                continue
            found.add(ex["id"])
            seen = fb.get("target", fb.get("ro", ""))  # « ro » : fichiers de la version 1
            if seen.strip() != ex["target"].strip():
                log.append(f"{ex['id']} : ignoré, la phrase a changé depuis la relecture (« {seen} » → « {ex['target']} »)")
                continue
            review = ex.setdefault("review", {})
            review.setdefault("lexicon", "non_fait")
            review.setdefault("back_translation", "non_fait")
            review.setdefault("reviewer", "non_fait")
            note = f"Relecture humaine du {date} : {fb.get('comment') or ('correct' if fb['verdict'] == 'ok' else 'à corriger')}"
            notes = review.get("notes", [])
            if note not in notes:
                review["notes"] = notes + [note]
            if fb["verdict"] == "a_corriger":
                review["human"] = "a_corriger"
                if ex["status"] != "rejete":
                    ex["status"] = "a_relire"
                log.append(f"{ex['id']} : à corriger → a_relire")
            else:
                review["human"] = "ok"
                log.append(f"{ex['id']} : correct")
            changed = True
        if changed:
            dump_exercises(path, items)
    for missing in sorted(set(by_id) - found):
        log.append(f"{missing} : exercice introuvable, retour ignoré")
    return log


def main() -> int:
    parser = argparse.ArgumentParser(description="Applique les retours de relecture humaine")
    parser.add_argument("fichier", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "content", help="dossier qui contient un sous-dossier par langue")
    args = parser.parse_args()
    try:
        feedback = json.loads(args.fichier.read_text(encoding="utf-8"))
        course_dir = args.content / str(feedback.get("language", ""))
        if not (course_dir / "langue.yaml").is_file():
            raise ReviewError(f"cours « {feedback.get('language')} » introuvable dans {args.content}")
        log = apply(feedback, course_dir)
    except (ReviewError, json.JSONDecodeError) as e:
        print(e, file=sys.stderr)
        return 1
    print("\n".join(log) or "Aucun retour.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
