"""Valeurs par défaut pour une langue sans module de contrôles propre (voir __init__.py)."""

from __future__ import annotations

NAME = "langue sans contrôles propres"
FORM_MIN_RULE: tuple = ()
INFINITIVE_MARKER: str | None = None
LEMMA_CHECKED = {"nom", "verbe", "adjectif"}
# Sans détecteurs, l'absence de détection n'est pas un doute : le contrôle est simplement « non fait ».
HAS_RULE_DETECTORS = False


def detect_rule(rule_id, groups, toks):
    return None


def check_agreement(sentence, vocab, rep, order=None):
    return None


def load_lexicon():
    return None


def fetch_lexicon():
    return None


def derived_variants(sentence: str) -> list[str]:
    return [sentence]
