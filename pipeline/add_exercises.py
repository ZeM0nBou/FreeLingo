"""Ajoute des exercices à partir de brouillons compacts.

    python3 pipeline/add_exercises.py brouillon.yaml

Le brouillon est une liste d'exercices pour une règle :

    rule: R01
    exercises:
      - {t: fr_ro, ro: Eu sunt acasă., fr: Je suis à la maison., also: [Sunt acasă.], ex: "explication"}
      - {t: trou, ro: Tu ești acasă., fr: Tu es à la maison., gap: ești, ins: "Complète avec « être »."}
      - {t: choix, ro: …, fr: …, gap: ești, wrong: [este, sunt], ins: …}
      - {t: ordre, ro: …, fr: …}
      - {t: ro_fr, ro: …, fr: …, also: [autres traductions]}
      - {t: transfo, ro: cafeaua, fr: le café, prompt: o cafea, ins: …}

Le script attribue les ids suivants (registre content/registre_ids.json), retrouve les mots
utilisés, remplit le trou, les choix, les étiquettes et les réponses acceptées. Les nouveaux
exercices sont `a_relire` et tous leurs contrôles `non_fait` : `validate.py --write` puis la
relecture décident de la suite.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as v  # noqa: E402
from build import load_content  # noqa: E402
from schemas_util import ROOT  # noqa: E402

TYPES = {
    "fr_ro": "traduction_fr_ro",
    "ro_fr": "traduction_ro_fr",
    "ordre": "remise_en_ordre",
    "trou": "phrase_a_trou",
    "choix": "choix_multiple",
    "transfo": "transformation",
}
FINAL_PUNCT = ".!?…"


class DraftError(Exception):
    pass


def word_ids(sentence: str, vocab: v.Vocabulary, order: int) -> list[str]:
    out = []
    for t in v.subtokens(sentence):
        for a in vocab.analyses(t, order):
            if a.word_id not in out:
                out.append(a.word_id)
    return out


SUBJECT_PRONOUNS = {"eu", "tu", "el", "ea", "noi", "voi", "ei", "ele"}


def derived_variants(ro: str) -> list[str]:
    """Variantes roumaines toujours correctes : pronom sujet omis, « e » pour « este »."""
    out = [ro]
    words = ro.split()
    # « voi » n'est le pronom « vous » que devant un verbe en -ți (voi mergeți, voi ați fost) :
    # dans « Voi merge » (j'irai), c'est l'auxiliaire du futur, qu'on ne peut pas omettre.
    is_vous = words[0].lower() != "voi" or (len(words) >= 2 and words[1].lower().endswith("ți"))
    if len(words) >= 2 and words[0].lower() in SUBJECT_PRONOUNS and is_vous:
        rest = words[1:]
        out.append(" ".join([rest[0][:1].upper() + rest[0][1:], *rest[1:]]))
    for s in list(out):
        if re.search(r"\b[Ee]ste\b", s):
            out.append(re.sub(r"\b([Ee])ste\b", r"\1", s))
    # formes contractées et formes pleines, toutes deux justes : n-am / nu am, nu-l / nu îl, să-l / să îl…
    for s in list(out):
        for alt in contraction_variants(s):
            if alt not in out:
                out.append(alt)
    return out


CONTRACTIONS = [
    (r"\b([Nn])-(am|ai|a|ați|au|o)\b", r"\1u \2"),
    (r"\b([Nn])u (am|ai|a|ați|au|o)\b", r"\1-\2"),
    (r"\b([Nn]u|[Ss]ă)-l\b", r"\1 îl"),
    (r"\b([Nn]u|[Ss]ă) îl\b", r"\1-l"),
    (r"\b([Nn]u|[Ss]ă)-i\b", r"\1 îi"),
    (r"\b([Nn]u|[Ss]ă) îi\b", r"\1-i"),
]


def contraction_variants(ro: str) -> list[str]:
    """Une variante par contraction possible (à l'oral comme à l'écrit, les deux formes sont correctes)."""
    out = []
    for pattern, repl in CONTRACTIONS:
        alt = re.sub(pattern, repl, ro)
        if alt != ro:
            out.append(alt)
    return out


def gap_prompt(ro: str, gap: str) -> str:
    if ro.count(gap) != 1:
        raise DraftError(f"« {gap} » doit apparaître une seule fois dans « {ro} »")
    return ro.replace(gap, "___", 1)


def expand(d: dict, ex_id: str, rule_id: str, vocab: v.Vocabulary, order: int) -> dict:
    if d.get("t") not in TYPES:
        raise DraftError(f"type inconnu : {d.get('t')}")
    t = TYPES[d["t"]]
    ro, fr = d["ro"], d["fr"]
    also = list(d.get("also") or [])
    ex = {"id": ex_id, "rule_id": rule_id, "word_ids": word_ids(ro, vocab, order), "type": t}
    fr_short = fr.rstrip(".").strip()  # on garde « ? » : la consigne doit dire que c'est une question
    default_ins = {
        "traduction_fr_ro": "Traduis en roumain.",
        "traduction_ro_fr": "Traduis en français.",
        "remise_en_ordre": f"Remets les mots dans l'ordre pour dire « {fr_short} ».",
    }
    ins = d.get("ins") or default_ins.get(t)
    if not ins:
        raise DraftError(f"{ex_id} : consigne (ins) obligatoire pour ce type")
    ex["instruction"] = ins
    ex["ro"], ex["fr"] = ro, fr
    if t in ("phrase_a_trou", "choix_multiple"):
        ex["prompt"] = gap_prompt(ro, d["gap"])
        answers = [d["gap"], *also]
        if t == "choix_multiple":
            choices = [d["gap"], *d["wrong"]]
            random.Random(ex_id).shuffle(choices)
            ex["choices"] = choices
    elif t == "transformation":
        ex["prompt"] = d["prompt"]
        answers = [ro, *also]
    elif t == "remise_en_ordre":
        ex["tokens"] = ro.rstrip(FINAL_PUNCT).split()
        answers = [ro, *also]
    elif t == "traduction_fr_ro":
        answers = [v2 for a in [ro, *also] for v2 in derived_variants(a)]
    else:  # traduction_ro_fr
        answers = [fr, *also]
    ex["accepted_answers"] = list(dict.fromkeys(answers))
    if d.get("strict"):
        ex["diacritics_strict"] = True
    if d.get("register"):
        ex["register"] = d["register"]
    if not d.get("ex"):
        raise DraftError(f"{ex_id} : explication (ex) obligatoire")
    ex["explanation"] = d["ex"]
    ex["status"] = "a_relire"
    ex["review"] = {"lexicon": "non_fait", "back_translation": "non_fait", "reviewer": "non_fait", "human": "non_fait"}
    return ex


def next_ids(registry: dict, language: str, n: int) -> list[str]:
    used = registry[language]["exercises"] + registry[language].get("retired_exercise_ids", [])
    start = max((int(i[1:]) for i in used), default=0) + 1
    return [f"E{k:05d}" for k in range(start, start + n)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Ajoute des exercices à partir d'un brouillon compact")
    parser.add_argument("brouillon", type=Path)
    parser.add_argument("--content", type=Path, default=ROOT / "content")
    args = parser.parse_args()

    draft = yaml.safe_load(args.brouillon.read_text(encoding="utf-8"))
    rule_id = draft["rule"]
    content = load_content(args.content)
    language = "ro"  # une seule langue pour l'instant (voir build.check_registry)
    rule_order = {r["id"]: r["order"] for r in content["rules"]}
    vocab = v.Vocabulary(content["words"], rule_order)
    order = vocab.order_of(rule_id)

    reg_path = args.content / "registre_ids.json"
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    ids = next_ids(registry, language, len(draft["exercises"]))
    try:
        new = [expand(d, i, rule_id, vocab, order) for d, i in zip(draft["exercises"], ids)]
    except (DraftError, KeyError) as e:
        print(f"Brouillon refusé : {e}", file=sys.stderr)
        return 1

    path = args.content / "exercises" / f"{rule_id}.yaml"
    if path.is_file():
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    else:
        path.write_text(f"# Exercices de la règle {rule_id}.\n", encoding="utf-8")
        items = []
    v.dump_exercises(path, items + new)
    registry[language]["exercises"] += ids
    reg_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(new)} exercice(s) ajouté(s) à {path.relative_to(args.content.parent)} : {ids[0]} à {ids[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
