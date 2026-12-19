"""Outils communs à toutes les langues : découpage des phrases, vocabulaire, rapports de contrôle.

Les contrôles propres à une langue (accords, détection de la règle, lexique de référence)
sont dans pipeline/langs/<langue>/ (voir pipeline/langs/__init__.py).
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field

PUNCT = ".,!?;:«»\"“”„()…¿¡"
# Types d'exercice dont la réponse attendue est dans la langue apprise.
TARGET_ANSWER_TYPES = {"choix_multiple", "phrase_a_trou", "remise_en_ordre", "transformation", "traduction_source_cible"}
# Catégories dont les mots n'ont qu'une forme : leur lemme est leur seule forme.
INVARIABLE = ("adverbe", "preposition", "conjonction", "interjection", "expression")


# --------------------------------------------------------------------------- outils texte

def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def strip_diacritics(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def tokens(sentence: str) -> list[str]:
    """Mots d'une phrase, en minuscules, sans ponctuation (les traits d'union restent)."""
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
    """Une lecture possible d'un mot de la phrase : tel mot du vocabulaire, sous telle forme."""
    word_id: str
    category: str
    key: str  # clé de forme (sg.def, pres.3sg…) ou « lemme »
    gender: str | None
    lemma: str = ""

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


def form_tokens(form: str, category: str, infinitive_marker: str | None = None) -> list[str]:
    """Mots d'une forme. Une particule d'infinitif (« a citi ») est retirée : citi."""
    toks = tokens(form)
    if infinitive_marker and category == "verbe" and len(toks) == 2 and toks[0] == infinitive_marker:
        toks = toks[1:]
    return toks


class Vocabulary:
    """Index des formes du vocabulaire autorisé.

    form_min_rule : formes qui supposent une règle déjà vue, même si le mot est connu avant
    (ex. roumain : l'article défini à partir de R02). Liste de (préfixe de clé, règle)."""

    def __init__(self, words: list[dict], rule_order: dict[str, int], form_min_rule=(), infinitive_marker: str | None = None):
        self.words = {w["id"]: w for w in words}
        self.rule_order = rule_order
        self.form_min_rule = tuple(form_min_rule)
        self.infinitive_marker = infinitive_marker
        self.index: dict[str, list[Analysis]] = defaultdict(list)
        for w in words:
            entries = dict(w.get("forms") or {})
            if not entries or w["category"] in INVARIABLE:
                entries.setdefault("lemme", w["lemma"])
            for key, form in entries.items():
                for t in self.form_tokens(form, w["category"]):
                    a = Analysis(w["id"], w["category"], key, w.get("gender"), w["lemma"])
                    if a not in self.index[t]:
                        self.index[t].append(a)

    def form_tokens(self, form: str, category: str) -> list[str]:
        return form_tokens(form, category, self.infinitive_marker)

    def order_of(self, rule_id: str) -> int:
        return self.rule_order.get(rule_id, int(rule_id[1:]))

    def analyses(self, token: str, max_order: int | None = None) -> list[Analysis]:
        found = self.index.get(token, [])
        if max_order is None:
            return found
        return [a for a in found if self.order_of(self.words[a.word_id]["available_from_rule"]) <= max_order
                and self.form_order(a.key) <= max_order]

    def form_rule(self, key: str) -> str | None:
        return next((rule for prefix, rule in self.form_min_rule if key.startswith(prefix)), None)

    def form_order(self, key: str) -> int:
        rule = self.form_rule(key)
        return self.order_of(rule) if rule else 0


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
