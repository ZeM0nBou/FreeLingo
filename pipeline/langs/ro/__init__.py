"""Contrôles propres au roumain (cours content/ro/).

- détection de la règle visée (R01 à R09) ;
- accords simples : un/o et genre du nom, doi/două, adjectif et nom, sujet et verbe, verbe après « să »,
  place des possessifs et des pronoms compléments ;
- lexique de référence : dictionnaire rospell + table de lemmes de spaCy (lexicon.py) ;
- réponses dérivées : pronom sujet omis, « e » pour « este », formes contractées (n-am / nu am).
"""

from __future__ import annotations

import re

from core import Analysis, ExerciseReport, Vocabulary, subtokens

NAME = "roumain"
INFINITIVE_MARKER = "a"  # « a citi » → citi
HAS_RULE_DETECTORS = True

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
    return any(a.category == "adjectif" and a.lemma in POSSESSIVE_LEMMAS for a in groups[k])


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
            if any(a.lemma in POSSESSIVE_LEMMAS for a in adjs):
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



# --------------------------------------------------------------------------- lexique de référence

def load_lexicon():
    from .lexicon import Lexicon

    return Lexicon.load()


def fetch_lexicon():
    from .lexicon import fetch

    return fetch()


# --------------------------------------------------------------------------- réponses dérivées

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


