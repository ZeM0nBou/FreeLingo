"""Contrôles propres à chaque langue apprise.

Chaque cours content/<langue>/ peut avoir un module pipeline/langs/<langue>/ (un paquet Python).
Sans module, le cours utilise generic.py : seuls les contrôles communs sont faits (schémas, ids,
vocabulaire autorisé, cohérence des exercices, doublons, diacritiques), et les contrôles linguistiques
manquants sont annoncés « non faits » dans le rapport, jamais comptés comme réussis.

Ce qu'un module de langue peut fournir (tout est facultatif, generic.py donne les valeurs par défaut) :

- NAME                       nom de la langue, pour les messages ;
- FORM_MIN_RULE              formes qui supposent une règle déjà vue : ((préfixe de clé, règle), …) ;
- INFINITIVE_MARKER          particule d'infinitif retirée des formes (roumain : « a » dans « a citi ») ;
- detect_rule(rule_id, groups, toks) -> bool | None
                             la règle visée est-elle dans la phrase ? None : pas de détecteur ;
- check_agreement(sentence, vocab, rep, order)
                             accords, conjugaison… ; ajoute des remarques à rep ;
- load_lexicon() -> objet | None
                             lexique de référence (méthode check(forme) -> .exists, .lemma) ;
- fetch_lexicon()            télécharge le lexique (python3 pipeline/lexicon.py --fetch) ;
- LEMMA_CHECKED              catégories dont le mot de base est vérifié dans le lexique ;
- derived_variants(phrase) -> list[str]
                             réponses toujours justes dérivées d'une phrase (pronom sujet omis…) ;
- HAS_RULE_DETECTORS         True si chaque règle doit avoir un détecteur (sinon : « doute »).
"""

from __future__ import annotations

import importlib
from types import SimpleNamespace

from . import generic

_FIELDS = [name for name in dir(generic) if not name.startswith("_") and name not in ("annotations",)]


def load(language: str) -> SimpleNamespace:
    """Le module de la langue, complété par les valeurs par défaut de generic.py."""
    try:
        mod = importlib.import_module(f"{__name__}.{language}")
    except ModuleNotFoundError as e:
        if e.name != f"{__name__}.{language}":
            raise
        mod = None
    ns = SimpleNamespace(**{name: getattr(generic, name) for name in _FIELDS})
    ns.CODE = language
    ns.SPECIFIC = mod is not None
    if mod is not None:
        for name in _FIELDS:
            if hasattr(mod, name):
                setattr(ns, name, getattr(mod, name))
    return ns
