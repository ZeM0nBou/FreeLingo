"""Ajoute des exercices à partir de brouillons compacts.

    python3 pipeline/add_exercises.py brouillon.yaml

Le brouillon est une liste d'exercices pour une règle d'un cours (exemple en roumain) :

    lang: ro          (facultatif si un seul cours)
    rule: R01
    exercises:
      - {t: vers_cible, target: Eu sunt acasă., tr: Je suis à la maison., also: [Sunt acasă.], ex: "explication"}
      - {t: trou, target: Tu ești acasă., tr: Tu es à la maison., gap: ești, ins: "Complète avec « être »."}
      - {t: choix, target: …, tr: …, gap: ești, wrong: [este, sunt], ins: …}
      - {t: ordre, target: …, tr: …}
      - {t: vers_source, target: …, tr: …, also: [autres traductions]}
      - {t: transfo, target: cafeaua, tr: le café, prompt: o cafea, ins: …}

« target » est la phrase dans la langue apprise, « tr » sa traduction dans la langue source.
Anciens noms encore acceptés : ro / fr, et les types fr_ro / ro_fr.

Le script attribue les ids suivants (registre content/<langue>/registre_ids.json), retrouve les mots
utilisés, remplit le trou, les choix, les étiquettes et les réponses acceptées. Les nouveaux
exercices sont `a_relire` et tous leurs contrôles `non_fait` : `validate.py --write` puis la
relecture décident de la suite.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
import validate as v  # noqa: E402
from build import CONTENT_ROOT, BuildError, course_dirs, load_content  # noqa: E402

TYPES = {
    "vers_cible": "traduction_source_cible",
    "vers_source": "traduction_cible_source",
    "fr_ro": "traduction_source_cible",
    "ro_fr": "traduction_cible_source",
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


def gap_prompt(ro: str, gap: str) -> str:
    if ro.count(gap) != 1:
        raise DraftError(f"« {gap} » doit apparaître une seule fois dans « {ro} »")
    return ro.replace(gap, "___", 1)


# Consignes par défaut si le cours n'en donne pas (langue.yaml : default_instructions).
DEFAULT_INSTRUCTIONS = {
    "traduction_source_cible": "Traduis en roumain.",
    "traduction_cible_source": "Traduis en français.",
    "remise_en_ordre": "Remets les mots dans l'ordre pour dire « {translation} ».",
}


def expand(d: dict, ex_id: str, rule_id: str, vocab: v.Vocabulary, order: int, lang=None,
           instructions: dict | None = None) -> dict:
    lang = lang or langs.load("ro")
    instructions = instructions or DEFAULT_INSTRUCTIONS
    if d.get("t") not in TYPES:
        raise DraftError(f"type inconnu : {d.get('t')}")
    t = TYPES[d["t"]]
    ro = d.get("target", d.get("ro"))
    fr = d.get("tr", d.get("translation", d.get("fr")))
    if not ro or not fr:
        raise DraftError(f"{ex_id} : « target » et « tr » sont obligatoires")
    also = list(d.get("also") or [])
    ex = {"id": ex_id, "rule_id": rule_id, "word_ids": word_ids(ro, vocab, order), "type": t}
    fr_short = fr.rstrip(".").strip()  # on garde « ? » : la consigne doit dire que c'est une question
    ins = d.get("ins") or (instructions.get(t) or "").replace("{translation}", fr_short)
    if not ins:
        raise DraftError(f"{ex_id} : consigne (ins) obligatoire pour ce type")
    ex["instruction"] = ins
    ex["target"], ex["translation"] = ro, fr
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
    elif t == "traduction_source_cible":
        answers = [v2 for a in [ro, *also] for v2 in lang.derived_variants(a)]
    else:  # traduction_cible_source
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


def next_ids(registry: dict, n: int) -> list[str]:
    used = registry.get("exercises", []) + registry.get("retired_exercise_ids", [])
    start = max((int(i[1:]) for i in used), default=0) + 1
    return [f"E{k:05d}" for k in range(start, start + n)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Ajoute des exercices à partir d'un brouillon compact")
    parser.add_argument("brouillon", type=Path)
    parser.add_argument("--content", type=Path, default=CONTENT_ROOT, help="dossier qui contient un sous-dossier par langue")
    parser.add_argument("--lang", help="cours visé (sinon : « lang » du brouillon, ou le seul cours existant)")
    args = parser.parse_args()

    draft = yaml.safe_load(args.brouillon.read_text(encoding="utf-8"))
    rule_id = draft["rule"]
    try:
        dirs = course_dirs(args.content, args.lang or draft.get("lang"))
    except BuildError as e:
        print(e, file=sys.stderr)
        return 1
    if len(dirs) != 1:
        print("Plusieurs cours : préciser --lang ou « lang: » dans le brouillon.", file=sys.stderr)
        return 1
    course_dir = dirs[0]
    content = load_content(course_dir)
    lang = langs.load(course_dir.name)
    vocab = v.make_vocabulary(content, lang)
    order = vocab.order_of(rule_id)
    instructions = {**DEFAULT_INSTRUCTIONS, **((content["course"] or {}).get("default_instructions") or {})}

    reg_path = course_dir / "registre_ids.json"
    registry = json.loads(reg_path.read_text(encoding="utf-8"))
    ids = next_ids(registry, len(draft["exercises"]))
    try:
        new = [expand(d, i, rule_id, vocab, order, lang, instructions) for d, i in zip(draft["exercises"], ids)]
    except (DraftError, KeyError) as e:
        print(f"Brouillon refusé : {e}", file=sys.stderr)
        return 1

    path = course_dir / "exercises" / f"{rule_id}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    else:
        path.write_text(f"# Exercices de la règle {rule_id}.\n", encoding="utf-8")
        items = []
    v.dump_exercises(path, items + new)
    registry.setdefault("exercises", []).extend(ids)
    reg_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(new)} exercice(s) ajouté(s) à {path.relative_to(args.content.parent)} : {ids[0]} à {ids[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
