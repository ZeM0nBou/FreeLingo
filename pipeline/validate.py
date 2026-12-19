#!/usr/bin/env python3
"""Validation du contenu (étape 3 du pipeline de qualité).

Contrôles :
1. structure : schémas, ids en double, registre des ids, ș/ț à virgule (repris de build.py) ;
2. pour chaque exercice :
   - chaque mot roumain est une forme du vocabulaire autorisé, disponible à cette règle ;
   - cohérence interne (trou + réponse = phrase, étiquettes = mots de la phrase, un seul bon choix…) ;
   - la règle visée est bien présente dans la phrase ;
   - accords simples : un/o et genre du nom, adjectif et nom, sujet et verbe, verbe après « să » ;
   - doublons ;
   - diacritiques : `diacritics_strict` est exigé si la réponse sans signes se confond avec une autre forme ;
3. lexique de référence (rospell + table de lemmes) : chaque forme existe et se rattache au bon mot ;
4. contre-traduction facultative (back_translate.py).

Un contrôle qui n'a pas pu être fait vaut « non_fait », jamais « ok ».

Usage :
  python3 pipeline/validate.py              rapport complet
  python3 pipeline/validate.py --write      met à jour review.lexicon, review.back_translation,
                                            diacritics_strict et le statut dans content/exercises/*.yaml
  python3 pipeline/validate.py --quick F    contrôle rapide (hook), sans lexique ni contre-traduction

Code de sortie 1 : erreur de structure, ou exercice publié (`valide`) qui ne passe plus les contrôles.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import check as structural_check  # noqa: E402
from build import load_content  # noqa: E402
from schemas_util import ROOT  # noqa: E402

PUNCT = ".,!?;:«»\"“”„()…"
PRONOUNS = {
    "eu": {"1sg"},
    "tu": {"2sg"},
    "el": {"3sg"},
    "ea": {"3sg"},
    "noi": {"1pl"},
    "voi": {"2pl"},
    "ei": {"3pl"},
    "ele": {"3pl"},
}
# Formes qui supposent une règle déjà vue, même si le mot est connu avant :
# l'article défini (R02), le pluriel (R03 : un scaun, două scaune), le subjonctif (R05).
FORM_MIN_RULE = (("sg.def", "R02"), ("pl.", "R03"), ("m.pl", "R03"), ("f.pl", "R03"), ("subj.", "R05"),
                 ("part", "R07"), ("aux.", "R07"), ("elid", "R07"), ("fut.", "R08"))
# Possessifs (R06) : adjectifs placés après un nom à l'article défini.
POSSESSIVE_LEMMAS = {"meu", "tău", "nostru", "vostru"}
# « lui, ei, lor » après un nom à l'article défini : possessifs de la 3e personne (casa ei), pas des sujets.
GENITIVE_PRONOUNS = {"lui", "ei", "lor"}
# Pronoms compléments (R09), formes pleines et élidées (l-am, nu-l, m-ai…).
CLITICS = {"mă", "m", "te", "îl", "l", "o", "ne", "vă", "v", "îi", "i", "le"}
# Genre et nombre attendus d'un adjectif après un pronom sujet (None : les deux genres possibles).
PRONOUN_AGREEMENT = {"el": {"m.sg"}, "ea": {"f.sg"}, "ei": {"m.pl"}, "ele": {"f.pl"},
                     "eu": {"m.sg", "f.sg"}, "tu": {"m.sg", "f.sg"}, "noi": {"m.pl", "f.pl"}, "voi": {"m.pl", "f.pl"}}
# Catégories dont on vérifie le mot de base dans la table de lemmes.
LEMMA_CHECKED = {"nom", "verbe", "adjectif"}
# Types d'exercice dont la réponse attendue est en roumain.
RO_ANSWER_TYPES = {"choix_multiple", "phrase_a_trou", "remise_en_ordre", "transformation", "traduction_fr_ro"}


# --------------------------------------------------------------------------- outils texte

def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def strip_diacritics(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def tokens(sentence: str) -> list[str]:
    """Mots d'une phrase roumaine, en minuscules, sans ponctuation (les traits d'union restent)."""
    out = []
    for raw in nfc(sentence).split():
        t = raw.strip(PUNCT).lower()
        if t and t != "-":
            out.append(t)
    return out


def subtokens(sentence: str) -> list[str]:
    """Comme tokens(), mais les mots à trait d'union sont coupés : « n-am » → n, am ; « văzut-o » → văzut, o."""
    return [p for t in tokens(sentence) for p in t.split("-") if p]


def canonical(sentence: str) -> str:
    return " ".join(tokens(sentence))


# --------------------------------------------------------------------------- vocabulaire

@dataclass(frozen=True)
class Analysis:
    word_id: str
    category: str
    key: str  # clé de forme (sg.def, pres.3sg…) ou « lemme »
    gender: str | None

    @property
    def number(self) -> str | None:
        if self.key.startswith(("sg.", "m.sg", "f.sg")):
            return "sg"
        if self.key.startswith(("pl.", "m.pl", "f.pl")):
            return "pl"
        return None

    @property
    def person(self) -> str | None:
        m = re.match(r"(?:pres|subj|aux|fut)\.(\d(?:sg|pl))", self.key)
        return m.group(1) if m else None


def form_tokens(form: str, category: str) -> list[str]:
    toks = tokens(form)
    if category == "verbe" and len(toks) == 2 and toks[0] == "a":  # « a citi » → citi
        toks = toks[1:]
    return toks


class Vocabulary:
    def __init__(self, words: list[dict], rule_order: dict[str, int]):
        self.words = {w["id"]: w for w in words}
        _LEMMAS.update({w["id"]: w["lemma"] for w in words})
        self.rule_order = rule_order
        self.index: dict[str, list[Analysis]] = defaultdict(list)
        for w in words:
            entries = dict(w.get("forms") or {})
            if not entries or w["category"] in ("adverbe", "preposition", "conjonction", "interjection", "expression"):
                entries.setdefault("lemme", w["lemma"])
            for key, form in entries.items():
                for t in form_tokens(form, w["category"]):
                    a = Analysis(w["id"], w["category"], key, w.get("gender"))
                    if a not in self.index[t]:
                        self.index[t].append(a)

    def order_of(self, rule_id: str) -> int:
        return self.rule_order.get(rule_id, int(rule_id[1:]))

    def analyses(self, token: str, max_order: int | None = None) -> list[Analysis]:
        found = self.index.get(token, [])
        if max_order is None:
            return found
        return [a for a in found if self.order_of(self.words[a.word_id]["available_from_rule"]) <= max_order
                and self.form_order(a.key) <= max_order]

    def form_order(self, key: str) -> int:
        for prefix, rule in FORM_MIN_RULE:
            if key.startswith(prefix):
                return self.order_of(rule)
        return 0


# --------------------------------------------------------------------------- résultats

@dataclass
class Issue:
    level: str  # « erreur » (bloquant) ou « doute » (à relire)
    message: str


@dataclass
class ExerciseReport:
    id: str
    issues: list[Issue] = field(default_factory=list)
    lexicon: str = "non_fait"
    lexicon_notes: list[str] = field(default_factory=list)
    back_translation: str = "non_fait"
    back_translation_note: str | None = None
    needs_strict: bool = False

    def add(self, level: str, message: str):
        self.issues.append(Issue(level, message))

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "erreur"]


# --------------------------------------------------------------------------- contrôles d'un exercice

def romanian_sentences(ex: dict) -> list[str]:
    """Phrases roumaines à contrôler : la phrase de référence et les réponses roumaines acceptées."""
    out = [ex["ro"]]
    if ex["type"] in RO_ANSWER_TYPES:
        prompt = ex.get("prompt") or ""
        if ex["type"] in ("phrase_a_trou", "choix_multiple") and "___" in prompt:
            # un trou se contrôle dans sa phrase : « meu » seul n'a pas de nom devant lui
            out += [prompt.replace("___", a, 1) for a in ex["accepted_answers"]]
        else:
            out += ex["accepted_answers"]
    return out


def check_vocabulary(ex: dict, vocab: Vocabulary, order: int, rep: ExerciseReport):
    seen = set()
    for sentence in romanian_sentences(ex):
        for t in subtokens(sentence):
            if t in seen:
                continue
            seen.add(t)
            if not vocab.analyses(t):
                rep.add("erreur", f"« {t} » n'est pas dans le vocabulaire (content/words.yaml)")
            elif not vocab.analyses(t, order):
                later = sorted({vocab.words[a.word_id]["available_from_rule"] for a in vocab.analyses(t)})
                later = sorted({
                    max(vocab.words[a.word_id]["available_from_rule"], next((r for p, r in FORM_MIN_RULE if a.key.startswith(p)), "R00"))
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
        if filled != canonical(ex["ro"]):
            rep.add("erreur", f"le trou rempli avec « {ex['accepted_answers'][0]} » ne redonne pas la phrase « {ex['ro']} »")
    if t == "choix_multiple":
        right = [c for c in ex["choices"] if canonical(c) in accepted]
        if len(right) != 1:
            rep.add("erreur", f"il faut exactement un bon choix, il y en a {len(right)}")
        if "___" in (ex.get("prompt") or ""):
            filled = canonical(ex["prompt"].replace("___", right[0] if right else "", 1))
            if right and filled != canonical(ex["ro"]):
                rep.add("erreur", "le bon choix placé dans le trou ne redonne pas la phrase roumaine")
    if t == "remise_en_ordre":
        if sorted(tokens(" ".join(ex["tokens"]))) != sorted(tokens(ex["ro"])):
            rep.add("erreur", "les étiquettes ne correspondent pas aux mots de la phrase")
        if canonical(ex["ro"]) not in accepted:
            rep.add("erreur", "la phrase roumaine doit figurer dans accepted_answers")
    if t == "traduction_fr_ro" and canonical(ex["ro"]) not in accepted:
        rep.add("erreur", "la phrase roumaine doit figurer dans accepted_answers")
    if t == "traduction_ro_fr":
        fr = [canonical(a) for a in ex["accepted_answers"]]
        if canonical(ex["fr"]) not in fr:
            rep.add("erreur", "la traduction française doit figurer dans accepted_answers")
    if len(set(accepted)) != len(accepted):
        rep.add("doute", "réponses acceptées en double")


def detect_rule(rule_id: str, sentence_analyses: list[list[Analysis]], toks: list[str]) -> bool | None:
    """True si la règle visée est présente, None si on ne sait pas la détecter."""
    flat = [a for group in sentence_analyses for a in group]
    if rule_id == "R01":
        return any(a.category == "verbe" and a.key.startswith("pres.") for a in flat)
    if rule_id == "R02":
        return any(a.category == "nom" and a.key.startswith("sg.def") for a in flat)
    if rule_id == "R03":
        return any(a.category == "nom" and a.gender == "n" for a in flat)
    if rule_id == "R04":
        return any(a.category == "nom" and a.key.startswith("pl.") for a in flat)
    if rule_id == "R06":
        return any(possessive_at(k, toks, sentence_analyses) for k in range(len(toks)))
    if rule_id == "R07":
        return any(participle_with_aux(k, sentence_analyses) for k in range(len(toks)))
    if rule_id == "R08":
        for k, t in enumerate(toks):
            if t == "o" and k + 2 < len(toks) and toks[k + 1] == "să":
                if any(a.category == "verbe" for a in sentence_analyses[k + 2]):
                    return True
            if any(a.key.startswith("fut.") for a in sentence_analyses[k]) and k + 1 < len(toks):
                if any(a.key == "inf" for a in sentence_analyses[k + 1]):
                    return True
        return False
    if rule_id == "R09":
        return any(clitic_at(k, toks, sentence_analyses) for k in range(len(toks)))
    if rule_id == "R05":
        for i, t in enumerate(toks[:-1]):
            if t == "să":
                nxt = i + 2 if toks[i + 1] == "nu" and i + 2 < len(toks) else i + 1
                if any(a.category == "verbe" for a in sentence_analyses[nxt]):
                    return True
        return False
    return None


def is_verb(group: list[Analysis]) -> bool:
    return any(a.category == "verbe" for a in group)


def is_aux(group: list[Analysis]) -> bool:
    """Auxiliaire du passé composé : am, ai, a, am, ați, au (et non are, avem, aveți)."""
    return any(a.word_id == "W0010" and (a.key.startswith("aux.") or a.key in ("pres.1sg", "pres.2sg", "pres.3pl"))
               for a in group)


def participle_with_aux(k: int, groups: list[list[Analysis]]) -> bool:
    """Participe précédé de l'auxiliaire (am mâncat, l-am văzut, n-am văzut)."""
    return any(a.key == "part" for a in groups[k]) and k > 0 and is_aux(groups[k - 1])


def possessive_at(k: int, toks: list[str], groups: list[list[Analysis]]) -> bool:
    """Possessif placé après un nom à l'article défini (mama mea, casa ei)."""
    if k == 0 or not any(a.category == "nom" and a.key.endswith(".def") for a in groups[k - 1]):
        return False
    if toks[k] in GENITIVE_PRONOUNS:
        return True
    return any(a.category == "adjectif" and form_lemma(a) in POSSESSIVE_LEMMAS for a in groups[k])


_LEMMAS: dict[str, str] = {}


def form_lemma(a: Analysis) -> str:
    return _LEMMAS.get(a.word_id, "")


def clitic_at(k: int, toks: list[str], groups: list[list[Analysis]]) -> bool:
    """Pronom complément devant un verbe (te văd, l-am văzut, să-l văd) ou « o » après le participe (văzut-o)."""
    if toks[k] not in CLITICS or not any(a.category == "pronom" for a in groups[k]):
        return False
    if k + 1 < len(toks) and is_verb(groups[k + 1]) and toks[k + 1] != "să":
        return True
    return toks[k] == "o" and k > 0 and any(a.key == "part" for a in groups[k - 1])


def subjunctive_ok(group: list[Analysis], vocab: Vocabulary) -> bool:
    """Le verbe après « să » : forme du subjonctif, ou présent aux personnes où il est identique."""
    for a in group:
        if a.category != "verbe":
            continue
        if a.key.startswith("subj."):
            return True
        forms = vocab.words[a.word_id]["forms"]
        if a.person in ("1sg", "2sg", "1pl", "2pl") and f"subj.{a.person}" not in forms:
            return True
    return False


ADJ_KEY = {("m", "sg"): "m.sg", ("n", "sg"): "m.sg", ("f", "sg"): "f.sg",
           ("m", "pl"): "m.pl", ("n", "pl"): "f.pl", ("f", "pl"): "f.pl"}


def check_agreement(sentence: str, vocab: Vocabulary, rep: ExerciseReport, order: int | None = None):
    """Accords simples. Seuls comptent les mots et formes déjà enseignés à cette règle (order).

    Chaque phrase est contrôlée à part : dans « Mama? Am văzut-o. », mama n'est pas le sujet de am."""
    parts = [p for p in re.split(r"(?<=[.?!…])\s+", sentence) if p.strip()]
    if len(parts) > 1:
        for p in parts:
            check_agreement(p, vocab, rep, order)
        return
    toks = subtokens(sentence)
    groups = [vocab.analyses(t, order) or vocab.analyses(t) for t in toks]
    # « lui, ei, lor » juste après un nom défini : possessifs, pas des pronoms sujets
    genitive = {k for k, t in enumerate(toks)
                if t in GENITIVE_PRONOUNS and k > 0 and any(a.category == "nom" and a.key.endswith(".def") for a in groups[k - 1])}
    subject = {k for k, t in enumerate(toks) if t in PRONOUNS and k not in genitive}
    nouns = [[a for a in g if a.category == "nom"] for g in groups]
    verbs = [[a for a in g if a.category == "verbe"] for g in groups]

    for i, t in enumerate(toks):
        nxt = nouns[i + 1] if i + 1 < len(toks) else []
        # un / o + nom
        if t in ("un", "o") and nxt and not any(v for v in verbs[i + 1:i + 2]):
            wanted = {"m", "n"} if t == "un" else {"f"}
            if not any(a.gender in wanted and a.key == "sg.indef" for a in nxt):
                rep.add("erreur", f"accord : « {t} {toks[i + 1]} » (article indéfini et genre du nom)")

        # doi / două + nom au pluriel
        if t in ("doi", "două") and nxt:
            wanted = {"m"} if t == "doi" else {"f", "n"}
            if not any(a.gender in wanted and a.key == "pl.indef" for a in nxt):
                rep.add("erreur", f"accord : « {t} {toks[i + 1]} » (doi devant un masculin, două devant un féminin ou un neutre)")

        # adjectif : s'accorde avec le dernier nom (ou pronom sujet) qui précède
        adjs = [a for a in groups[i] if a.category == "adjectif"]
        if adjs and not nouns[i] and t not in PRONOUNS:
            # possessif : après un nom à l'article défini
            if any(form_lemma(a) in POSSESSIVE_LEMMAS for a in adjs):
                if i == 0 or not any(a.category == "nom" and a.key.endswith(".def") for a in groups[i - 1]):
                    rep.add("erreur", f"possessif : « {t} » se place après un nom à l'article défini (mama mea)")
            j = next((k for k in range(i - 1, -1, -1) if nouns[k] or k in subject), None)
            if j is not None and "și" not in toks[max(0, j - 3):i]:  # « X și Y » : accord avec les deux, non vérifié
                if nouns[j]:
                    wanted = {ADJ_KEY.get((a.gender, a.number)) for a in nouns[j]}
                else:
                    wanted = PRONOUN_AGREEMENT[toks[j]]
                if not any(a.key in wanted for a in adjs):
                    rep.add("erreur", f"accord : l'adjectif « {t} » ne s'accorde pas avec « {toks[j]} »")

        # sujet + verbe conjugué
        if verbs[i] and not nouns[i] and i > 0:
            persons = {a.person for a in verbs[i] if a.person}
            if not persons:
                continue
            prev_tok = toks[i - 1]
            # futur soutenu : « voi merge » (j'irai), l'infinitif ne s'accorde pas avec « voi »
            if any(a.key == "inf" for a in verbs[i]) and any(a.key.startswith("fut.") for a in groups[i - 1]):
                continue
            if i - 1 in subject:
                if not persons & PRONOUNS[prev_tok]:
                    rep.add("erreur", f"conjugaison : « {prev_tok} {t} » (le verbe ne va pas avec le pronom)")
            elif nouns[i - 1] and (i == 1 or toks[i - 2] in ("un", "o")):
                # nom sujet en tête de phrase (« Băiatul citește », « Un băiat citește »)
                numbers = {a.number for a in nouns[i - 1] if a.number}
                expected = {"3sg"} if numbers == {"sg"} else {"3pl"} if numbers == {"pl"} else {"3sg", "3pl"}
                if not persons & expected:
                    rep.add("erreur", f"conjugaison : « {toks[i - 1]} {t} » (un nom sujet demande la 3e personne)")

        # « o » complément avant l'auxiliaire : « o am văzut » → « am văzut-o »
        if t == "o" and i + 2 < len(toks) and is_aux(groups[i + 1]) and any(a.key == "part" for a in groups[i + 2]):
            rep.add("erreur", "pronom : au passé composé, « o » se place après le participe (am văzut-o)")

        # să + verbe (les pronoms compléments peuvent s'intercaler : să-l văd, să nu te văd)
        if t == "să" and i + 1 < len(toks):
            j = i + 1
            while j < len(toks) - 1 and (toks[j] in ("nu", "n") or toks[j] in CLITICS):
                j += 1
            if verbs[j] and not subjunctive_ok(groups[j], vocab):
                rep.add("erreur", f"conjugaison : après « să », « {toks[j]} » doit être au subjonctif")


def needs_strict(ex: dict, vocab: Vocabulary) -> bool:
    """Vrai si une réponse sans diacritiques se confond avec une autre forme des mots de l'exercice.

    Seules comptent les formes déjà enseignées à cette règle : en R01, mașina (article défini, R02)
    n'est pas une forme visée, donc « masina » pour mașină reste accepté avec un avertissement."""
    if ex["type"] not in RO_ANSWER_TYPES:
        return False
    order = vocab.order_of(ex["rule_id"])
    forms = set()
    for wid in ex["word_ids"]:
        w = vocab.words.get(wid)
        if w:
            for key, f in (w.get("forms") or {}).items():
                if vocab.form_order(key) <= order:
                    forms.update(form_tokens(f, w["category"]))
    for ans in ex["accepted_answers"]:
        for t in subtokens(ans):
            # seul l'oubli d'un signe pose problème (casă tapé « casa ») : un signe en trop est déjà refusé
            if t == strip_diacritics(t):
                continue
            if any(f != t and strip_diacritics(f) == strip_diacritics(t) for f in forms):
                return True
    return False


def check_exercise(ex: dict, vocab: Vocabulary, rule_ids: set[str]) -> ExerciseReport:
    rep = ExerciseReport(ex["id"])
    if ex["rule_id"] not in rule_ids:
        rep.add("erreur", f"règle {ex['rule_id']} absente de content/rules")
    order = vocab.order_of(ex["rule_id"])
    check_vocabulary(ex, vocab, order, rep)
    check_consistency(ex, rep)
    for s in romanian_sentences(ex):
        check_agreement(s, vocab, rep, order)
    toks = subtokens(ex["ro"])
    found = detect_rule(ex["rule_id"], [vocab.analyses(t, order) or vocab.analyses(t) for t in toks], toks)
    if found is False:
        rep.add("erreur", f"la règle visée ({ex['rule_id']}) n'apparaît pas dans « {ex['ro']} »")
    elif found is None:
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
        key = (ex["type"], canonical(ex["ro"]))
        if key in seen:
            reports[ex["id"]].add("erreur", f"doublon de {seen[key]} (même phrase, même type d'exercice)")
        else:
            seen[key] = ex["id"]


# --------------------------------------------------------------------------- lexique

def load_homographs(content_dir: Path) -> dict[tuple[str, str], str]:
    """Homographes connus : (forme, mot attendu) -> mot que donne la table de lemmes.

    La table de spaCy ne garde qu'un mot de base par forme (« fete » : a făta, pas fată).
    Chaque entrée de content/lexique_homographes.yaml est justifiée et relue."""
    path = content_dir / "lexique_homographes.yaml"
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return {(e["forme"], e["mot"]): e["table"] for e in data}


def check_lexicon(exercises: list[dict], vocab: Vocabulary, lexicon, reports: dict[str, ExerciseReport],
                  homographs: dict[tuple[str, str], str] | None = None):
    """Chaque forme roumaine utilisée doit exister, et se rattacher au bon mot de base si la table la connaît.

    Exception : un homographe listé (même forme, autre mot dans la table) est accepté si rospell
    connaît la forme et que la table donne exactement le mot noté dans la liste."""
    homographs = homographs or {}
    if lexicon is None:
        for rep in reports.values():
            rep.lexicon = "non_fait"
            rep.lexicon_notes = ["Lexique de référence absent (python3 pipeline/lexicon.py --fetch)."]
        return
    for ex in exercises:
        rep = reports[ex["id"]]
        notes = []
        whole = sorted({t for s in romanian_sentences(ex) for t in tokens(s)})
        for t in whole:
            if not lexicon.check(t).exists:
                notes.append(f"« {t} » absent du dictionnaire rospell")
        # rattachement au mot de base, mot par mot (les parties de « l-am văzut-o » sont vérifiées une à une)
        for t in sorted({p for w in whole if lexicon.check(w).exists for p in w.split("-") if p}):
            c = lexicon.check(t)
            for a in vocab.analyses(t):
                if a.category not in LEMMA_CHECKED:
                    continue
                expected = form_tokens(vocab.words[a.word_id]["lemma"], a.category)[-1]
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
    content = load_content(content_dir)
    problems = structural_check(content)
    rules = {r["id"]: r for r in content["rules"]}
    rule_order = {r["id"]: r["order"] for r in content["rules"]}
    vocab = Vocabulary(content["words"], rule_order)
    exercises = content["exercises"]
    reports = {ex["id"]: check_exercise(ex, vocab, set(rules)) for ex in exercises}
    check_duplicates(exercises, reports)
    check_lexicon(exercises, vocab, lexicon, reports, load_homographs(content_dir))
    if back_translator is not None:
        for ex in exercises:
            if ex["status"] != "rejete":
                res = back_translator.check(ex["ro"], ex["fr"])
                reports[ex["id"]].back_translation = res.status
                reports[ex["id"]].back_translation_note = res.note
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Validation du contenu FreeLingo")
    parser.add_argument("--content", type=Path, default=ROOT / "content")
    parser.add_argument("--quick", nargs="?", const="", metavar="FICHIER",
                        help="contrôle rapide, sans lexique ni contre-traduction (utilisé par le hook)")
    parser.add_argument("--write", action="store_true", help="mettre à jour les champs de relecture et les statuts")
    args = parser.parse_args()

    lexicon = back = None
    if args.quick is None:
        from back_translate import BackTranslator
        from lexicon import Lexicon

        lexicon = Lexicon.load()
        back = BackTranslator.from_env()

    try:
        problems, reports, content = validate(args.content, lexicon, back)
    except yaml.YAMLError as e:
        print(f"YAML illisible : {e}", file=sys.stderr)
        return 1

    if args.quick is not None:
        # Le hook ne bloque que sur les erreurs franches (structure, mots inconnus, accords…).
        errors = [f"{i}: {e.message}" for i, r in reports.items() for e in r.errors]
        for line in problems + errors:
            print(line, file=sys.stderr)
        return 1 if problems or errors else 0

    print(report_text(problems, reports, content))
    if args.write and not problems:
        for c in write_back(args.content, reports):
            print("  →", c)
        problems2, reports2, content2 = validate(args.content, lexicon, back)
        return 1 if problems2 or published_failures(reports2, content2) else 0
    failing = published_failures(reports, content)
    if failing:
        print(f"Exercices publiés qui ne passent plus les contrôles : {', '.join(failing)} (lancer --write)")
    return 1 if problems or failing else 0


if __name__ == "__main__":
    sys.exit(main())
