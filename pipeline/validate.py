#!/usr/bin/env python3
"""Validation du contenu (pipeline de qualité), pour chaque cours content/<langue>/.

Contrôles communs à toutes les langues :
1. structure : schémas, ids en double, registre des ids, caractères interdits (repris de build.py) ;
2. pour chaque exercice :
   - chaque mot de la langue apprise est une forme du vocabulaire autorisé, disponible à cette règle ;
   - cohérence interne (trou + réponse = phrase, étiquettes = mots de la phrase, un seul bon choix…) ;
   - doublons ;
   - diacritiques : `diacritics_strict` est exigé si la réponse sans signes se confond avec une autre forme ;
3. contre-traduction facultative (back_translate.py).

Contrôles propres à une langue (pipeline/langs/<langue>/, voir pipeline/langs/__init__.py) :
règle visée présente, accords et conjugaison, lexique de référence. Pour le roumain : rospell + table de lemmes.

Un contrôle qui n'a pas pu être fait vaut « non_fait », jamais « ok ».

Usage :
  python3 pipeline/validate.py              rapport complet, tous les cours
  python3 pipeline/validate.py --lang ro    un seul cours
  python3 pipeline/validate.py --write      met à jour review.lexicon, review.back_translation,
                                            diacritics_strict et le statut dans content/<langue>/exercises/*.yaml
  python3 pipeline/validate.py --quick F    contrôle rapide (hook), sans lexique ni contre-traduction

Code de sortie 1 : erreur de structure, ou exercice publié (`valide`) qui ne passe plus les contrôles.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import langs  # noqa: E402
from build import CONTENT_ROOT, BuildError, course_dirs, load_content  # noqa: E402
from build import check as structural_check  # noqa: E402
from core import (  # noqa: E402,F401
    TARGET_ANSWER_TYPES,
    Analysis,
    ExerciseReport,
    Issue,
    Vocabulary,
    canonical,
    strip_diacritics,
    subtokens,
    tokens,
)


def make_vocabulary(content: dict, lang) -> Vocabulary:
    rule_order = {r["id"]: r["order"] for r in content["rules"]}
    return Vocabulary(content["words"], rule_order, lang.FORM_MIN_RULE, lang.INFINITIVE_MARKER)


# --------------------------------------------------------------------------- contrôles d'un exercice

def target_sentences(ex: dict) -> list[str]:
    """Phrases dans la langue apprise à contrôler : la phrase de référence et les réponses acceptées dans cette langue."""
    out = [ex["target"]]
    if ex["type"] in TARGET_ANSWER_TYPES:
        prompt = ex.get("prompt") or ""
        if ex["type"] in ("phrase_a_trou", "choix_multiple") and "___" in prompt:
            # un trou se contrôle dans sa phrase : « meu » seul n'a pas de nom devant lui
            out += [prompt.replace("___", a, 1) for a in ex["accepted_answers"]]
        else:
            out += ex["accepted_answers"]
    return out


def check_vocabulary(ex: dict, vocab: Vocabulary, order: int, rep: ExerciseReport):
    seen = set()
    for sentence in target_sentences(ex):
        for t in subtokens(sentence):
            if t in seen:
                continue
            seen.add(t)
            if not vocab.analyses(t):
                rep.add("erreur", f"« {t} » n'est pas dans le vocabulaire (words.yaml)")
            elif not vocab.analyses(t, order):
                later = sorted({
                    max(vocab.words[a.word_id]["available_from_rule"], vocab.form_rule(a.key) or "R00")
                    for a in vocab.analyses(t)
                })
                rep.add("erreur", f"« {t} » n'est disponible qu'à partir de {', '.join(later)}")
    for wid in ex["word_ids"]:
        if wid not in vocab.words:
            rep.add("erreur", f"mot {wid} inconnu dans word_ids")


def check_consistency(ex: dict, rep: ExerciseReport):
    accepted = [canonical(a) for a in ex["accepted_answers"]]
    t = ex["type"]
    if t == "phrase_a_trou":
        filled = canonical(ex["prompt"].replace("___", ex["accepted_answers"][0], 1))
        if filled != canonical(ex["target"]):
            rep.add("erreur", f"le trou rempli avec « {ex['accepted_answers'][0]} » ne redonne pas la phrase « {ex['target']} »")
    if t == "choix_multiple":
        right = [c for c in ex["choices"] if canonical(c) in accepted]
        if len(right) != 1:
            rep.add("erreur", f"il faut exactement un bon choix, il y en a {len(right)}")
        if "___" in (ex.get("prompt") or ""):
            filled = canonical(ex["prompt"].replace("___", right[0] if right else "", 1))
            if right and filled != canonical(ex["target"]):
                rep.add("erreur", "le bon choix placé dans le trou ne redonne pas la phrase (target)")
    if t == "remise_en_ordre":
        if sorted(tokens(" ".join(ex["tokens"]))) != sorted(tokens(ex["target"])):
            rep.add("erreur", "les étiquettes ne correspondent pas aux mots de la phrase")
        if canonical(ex["target"]) not in accepted:
            rep.add("erreur", "la phrase (target) doit figurer dans accepted_answers")
    if t == "traduction_source_cible" and canonical(ex["target"]) not in accepted:
        rep.add("erreur", "la phrase (target) doit figurer dans accepted_answers")
    if t == "traduction_cible_source" and canonical(ex["translation"]) not in accepted:
        rep.add("erreur", "la traduction (translation) doit figurer dans accepted_answers")
    if len(set(accepted)) != len(accepted):
        rep.add("doute", "réponses acceptées en double")


def needs_strict(ex: dict, vocab: Vocabulary) -> bool:
    """Vrai si une réponse sans diacritiques se confond avec une autre forme des mots de l'exercice.

    Seules comptent les formes déjà enseignées à cette règle : en R01, mașina (article défini, R02)
    n'est pas une forme visée, donc « masina » pour mașină reste accepté avec un avertissement."""
    if ex["type"] not in TARGET_ANSWER_TYPES:
        return False
    order = vocab.order_of(ex["rule_id"])
    forms = set()
    for wid in ex["word_ids"]:
        w = vocab.words.get(wid)
        if w:
            for key, f in (w.get("forms") or {}).items():
                if vocab.form_order(key) <= order:
                    forms.update(vocab.form_tokens(f, w["category"]))
    for ans in ex["accepted_answers"]:
        for t in subtokens(ans):
            # seul l'oubli d'un signe pose problème (casă tapé « casa ») : un signe en trop est déjà refusé
            if t == strip_diacritics(t):
                continue
            if any(f != t and strip_diacritics(f) == strip_diacritics(t) for f in forms):
                return True
    return False


def check_exercise(ex: dict, vocab: Vocabulary, rule_ids: set[str], lang=None) -> ExerciseReport:
    lang = lang or langs.load("generic")
    rep = ExerciseReport(ex["id"])
    if ex["rule_id"] not in rule_ids:
        rep.add("erreur", f"règle {ex['rule_id']} absente de rules/")
    order = vocab.order_of(ex["rule_id"])
    check_vocabulary(ex, vocab, order, rep)
    check_consistency(ex, rep)
    for s in target_sentences(ex):
        lang.check_agreement(s, vocab, rep, order)
    toks = subtokens(ex["target"])
    found = lang.detect_rule(ex["rule_id"], [vocab.analyses(t, order) or vocab.analyses(t) for t in toks], toks)
    if found is False:
        rep.add("erreur", f"la règle visée ({ex['rule_id']}) n'apparaît pas dans « {ex['target']} »")
    elif found is None and lang.HAS_RULE_DETECTORS:
        rep.add("doute", f"pas de détecteur automatique pour la règle {ex['rule_id']}")
    rep.needs_strict = needs_strict(ex, vocab)
    if rep.needs_strict and not ex.get("diacritics_strict"):
        rep.add("doute", "diacritics_strict devrait valoir true (une réponse sans signes se confond avec une autre forme)")
    return rep


def check_duplicates(exercises: list[dict], reports: dict[str, ExerciseReport]):
    seen: dict[tuple[str, str], str] = {}
    for ex in exercises:
        if ex["status"] == "rejete":
            continue
        key = (ex["type"], canonical(ex["target"]))
        if key in seen:
            reports[ex["id"]].add("erreur", f"doublon de {seen[key]} (même phrase, même type d'exercice)")
        else:
            seen[key] = ex["id"]


# --------------------------------------------------------------------------- lexique

def load_homographs(content_dir: Path) -> dict[tuple[str, str], str]:
    """Homographes connus : (forme, mot attendu) -> mot que donne la table de lemmes.

    La table de spaCy ne garde qu'un mot de base par forme (« fete » : a făta, pas fată).
    Chaque entrée de content/<langue>/lexique_homographes.yaml est justifiée et relue."""
    path = content_dir / "lexique_homographes.yaml"
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return {(e["forme"], e["mot"]): e["table"] for e in data}


def check_lexicon(exercises: list[dict], vocab: Vocabulary, lexicon, reports: dict[str, ExerciseReport],
                  homographs: dict[tuple[str, str], str] | None = None, lemma_checked=("nom", "verbe", "adjectif"),
                  absent_note: str = "Lexique de référence absent (python3 pipeline/lexicon.py --fetch)."):
    """Chaque forme roumaine utilisée doit exister, et se rattacher au bon mot de base si la table la connaît.

    Exception : un homographe listé (même forme, autre mot dans la table) est accepté si rospell
    connaît la forme et que la table donne exactement le mot noté dans la liste."""
    homographs = homographs or {}
    if lexicon is None:
        for rep in reports.values():
            rep.lexicon = "non_fait"
            rep.lexicon_notes = [absent_note]
        return
    for ex in exercises:
        rep = reports[ex["id"]]
        notes = []
        whole = sorted({t for s in target_sentences(ex) for t in tokens(s)})
        for t in whole:
            if not lexicon.check(t).exists:
                notes.append(f"« {t} » absent du dictionnaire de référence")
        # rattachement au mot de base, mot par mot (les parties de « l-am văzut-o » sont vérifiées une à une)
        for t in sorted({p for w in whole if lexicon.check(w).exists for p in w.split("-") if p}):
            c = lexicon.check(t)
            for a in vocab.analyses(t):
                if a.category not in lemma_checked:
                    continue
                expected = vocab.form_tokens(vocab.words[a.word_id]["lemma"], a.category)[-1]
                if c.lemma is None and t != expected:
                    notes.append(f"« {t} » : rattachement à « {expected} » non confirmé par la table de lemmes")
                elif c.lemma is not None and c.lemma != expected and t != expected:
                    if homographs.get((t, expected)) == c.lemma:
                        continue
                    notes.append(f"« {t} » : la table de lemmes le rattache à « {c.lemma} », pas à « {expected} »")
        rep.lexicon = "echec" if notes else "ok"
        rep.lexicon_notes = notes


# --------------------------------------------------------------------------- statut

def decide_status(ex: dict, rep: ExerciseReport) -> str:
    """Statut proposé. `rejete` ne change jamais ; `valide` exige tous les contrôles disponibles au vert."""
    if ex["status"] == "rejete":
        return "rejete"
    review = ex.get("review") or {}
    blocking = (
        rep.issues
        or rep.lexicon == "echec"
        or rep.back_translation == "ecart"
        or review.get("reviewer") != "ok"
        or review.get("human") == "a_corriger"
    )
    return "a_relire" if blocking else "valide"


def validate(content_dir: Path, lexicon=None, back_translator=None) -> tuple[list[str], dict[str, ExerciseReport], dict]:
    """Valide un cours (content/<langue>/). lexicon : lexique de référence déjà chargé, ou None (« non_fait »)."""
    content = load_content(content_dir)
    problems = structural_check(content)
    course = content.get("course") or {}
    lang = langs.load(course.get("language") or content_dir.name)
    rules = {r["id"]: r for r in content["rules"]}
    vocab = make_vocabulary(content, lang)
    exercises = content["exercises"]
    reports = {ex["id"]: check_exercise(ex, vocab, set(rules), lang) for ex in exercises}
    check_duplicates(exercises, reports)
    absent = ("Lexique de référence absent (python3 pipeline/lexicon.py --fetch)." if lang.SPECIFIC
              else f"Pas de lexique de référence pour « {lang.CODE} » (pipeline/langs/{lang.CODE}/ à écrire).")
    check_lexicon(exercises, vocab, lexicon, reports, load_homographs(content_dir), lang.LEMMA_CHECKED, absent)
    if back_translator is not None:
        for ex in exercises:
            if ex["status"] != "rejete":
                res = back_translator.check(ex["target"], ex["translation"], lang.CODE, course.get("source_language", "fr"))
                reports[ex["id"]].back_translation = res.status
                reports[ex["id"]].back_translation_note = res.note
    content["lang"] = lang
    return problems, reports, content


# --------------------------------------------------------------------------- écriture YAML

class _Dumper(yaml.SafeDumper):
    pass


def _repr_list(dumper, data):
    # listes courtes de mots sur une ligne (word_ids, réponses) ; notes longues une par ligne
    flow = 0 < len(data) and all(isinstance(x, str) and len(x) <= 60 for x in data)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


_Dumper.add_representer(list, _repr_list)


def dump_exercises(path: Path, items: list[dict]):
    header = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            header.append(line)
        else:
            break
    body = yaml.dump(items, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=200)
    path.write_text("\n".join(header + [body.rstrip()]) + "\n", encoding="utf-8")


def write_back(content_dir: Path, reports: dict[str, ExerciseReport]) -> list[str]:
    """Écrit les résultats dans content_dir/exercises/*.yaml (content_dir : dossier d'un cours)."""
    changes = []
    for path in sorted((content_dir / "exercises").glob("*.yaml")):
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        changed = False
        for ex in items:
            rep = reports.get(ex["id"])
            if rep is None:
                continue
            review = ex.setdefault("review", {})
            before = (ex["status"], review.get("lexicon"), review.get("back_translation"), ex.get("diacritics_strict"))
            if rep.needs_strict:
                ex["diacritics_strict"] = True
            review["lexicon"] = rep.lexicon
            review["back_translation"] = rep.back_translation
            review.setdefault("reviewer", "non_fait")
            review.setdefault("human", "non_fait")
            auto = [f"Lexique : {n}" for n in rep.lexicon_notes] + [f"Contrôle : {i.message}" for i in rep.issues]
            if rep.back_translation_note:
                auto.append(f"Contre-traduction : {rep.back_translation_note}")
            kept = [n for n in review.get("notes", []) if not n.startswith(("Lexique", "Contrôle :", "Contre-traduction :"))]
            if kept + auto:
                review["notes"] = kept + auto
            else:
                review.pop("notes", None)
            ex["status"] = decide_status(ex, rep)
            after = (ex["status"], review.get("lexicon"), review.get("back_translation"), ex.get("diacritics_strict"))
            if before != after:
                changed = True
                changes.append(f"{ex['id']} : statut {before[0]} → {after[0]}, lexique {before[1]} → {after[1]}")
        if changed:
            dump_exercises(path, items)
    return changes


# --------------------------------------------------------------------------- rapport

def report_text(problems: list[str], reports: dict[str, ExerciseReport], content: dict) -> str:
    lines = []
    if problems:
        lines.append("STRUCTURE")
        lines += [f"  ✗ {p}" for p in problems]
    statuses = {ex["id"]: ex["status"] for ex in content["exercises"]}
    for ex_id, rep in reports.items():
        flags = []
        if rep.issues or rep.lexicon == "echec" or rep.back_translation == "ecart":
            flags.append(f"{ex_id} ({statuses[ex_id]}) — lexique {rep.lexicon}, contre-traduction {rep.back_translation}")
            flags += [f"  {'✗' if i.level == 'erreur' else '?'} {i.message}" for i in rep.issues]
            flags += [f"  ? {n}" for n in rep.lexicon_notes]
            if rep.back_translation_note:
                flags.append(f"  ? {rep.back_translation_note}")
            lines += flags
    total = len(reports)
    ok = sum(1 for r in reports.values() if not r.issues and r.lexicon != "echec" and r.back_translation != "ecart")
    lex = {s: sum(1 for r in reports.values() if r.lexicon == s) for s in ("ok", "echec", "non_fait")}
    bt = {s: sum(1 for r in reports.values() if r.back_translation == s) for s in ("ok", "ecart", "non_fait")}
    lang = content.get("lang")
    if lang is not None and not lang.SPECIFIC:
        lines.append(f"Contrôles non faits (pas de module pipeline/langs/{lang.CODE}/) : règle visée, accords, lexique de référence.")
    lines.append(
        f"{ok}/{total} exercice(s) sans remarque. Lexique : {lex['ok']} ok, {lex['echec']} échec, {lex['non_fait']} non fait. "
        f"Contre-traduction : {bt['ok']} ok, {bt['ecart']} écart, {bt['non_fait']} non faite."
    )
    return "\n".join(lines)


def published_failures(reports: dict[str, ExerciseReport], content: dict) -> list[str]:
    out = []
    for ex in content["exercises"]:
        rep = reports[ex["id"]]
        if ex["status"] == "valide" and decide_status(ex, rep) != "valide":
            out.append(ex["id"])
    return out


def run_course(course_dir: Path, args) -> int:
    lang = langs.load(course_dir.name)
    lexicon = back = None
    if args.quick is None:
        from back_translate import BackTranslator

        lexicon = lang.load_lexicon()
        back = BackTranslator.from_env()

    try:
        problems, reports, content = validate(course_dir, lexicon, back)
    except yaml.YAMLError as e:
        print(f"[{course_dir.name}] YAML illisible : {e}", file=sys.stderr)
        return 1

    if args.quick is not None:
        # Le hook ne bloque que sur les erreurs franches (structure, mots inconnus, accords…).
        errors = [f"{i}: {e.message}" for i, r in reports.items() for e in r.errors]
        for line in problems + errors:
            print(f"[{course_dir.name}] {line}", file=sys.stderr)
        return 1 if problems or errors else 0

    print(f"=== Cours « {course_dir.name} »")
    print(report_text(problems, reports, content))
    if args.write and not problems:
        for c in write_back(course_dir, reports):
            print("  →", c)
        problems2, reports2, content2 = validate(course_dir, lexicon, back)
        return 1 if problems2 or published_failures(reports2, content2) else 0
    failing = published_failures(reports, content)
    if failing:
        print(f"Exercices publiés qui ne passent plus les contrôles : {', '.join(failing)} (lancer --write)")
    return 1 if problems or failing else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Validation du contenu FreeLingo")
    parser.add_argument("--content", type=Path, default=CONTENT_ROOT, help="dossier qui contient un sous-dossier par langue")
    parser.add_argument("--lang", help="ne valider que ce cours (ex. ro)")
    parser.add_argument("--quick", nargs="?", const="", metavar="FICHIER",
                        help="contrôle rapide, sans lexique ni contre-traduction (utilisé par le hook)")
    parser.add_argument("--write", action="store_true", help="mettre à jour les champs de relecture et les statuts")
    args = parser.parse_args()
    try:
        dirs = course_dirs(args.content, args.lang)
    except BuildError as e:
        print(e, file=sys.stderr)
        return 1
    if not dirs:
        print(f"Aucun cours dans {args.content} (dossiers avec langue.yaml).", file=sys.stderr)
        return 1
    return max(run_course(d, args) for d in dirs)


if __name__ == "__main__":
    sys.exit(main())
