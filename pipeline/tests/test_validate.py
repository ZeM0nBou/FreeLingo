"""Tests de validate.py avec des phrases volontairement fausses.

Chaque test part d'une copie du contenu réel, ajoute ou modifie un exercice, et vérifie
que le défaut est repéré (ou, pour les cas justes, qu'aucune fausse alerte n'est levée).
"""

import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate as v  # noqa: E402
from lexicon import Lexicon  # noqa: E402
from schemas_util import ROOT  # noqa: E402


# --------------------------------------------------------------------------- outils

@pytest.fixture
def content(tmp_path):
    dst = tmp_path / "content"
    shutil.copytree(ROOT / "content", dst)
    return dst


def base_exercise(**changes):
    ex = {
        "id": "E09000",
        "rule_id": "R02",
        "word_ids": ["W0001", "W0003"],
        "type": "traduction_fr_ro",
        "instruction": "Traduis en roumain.",
        "ro": "Băiatul citește.",
        "fr": "Le garçon lit.",
        "accepted_answers": ["Băiatul citește."],
        "explanation": "Explication.",
        "status": "valide",
        "review": {"lexicon": "non_fait", "back_translation": "non_fait", "reviewer": "ok", "human": "non_fait"},
    }
    ex.update(changes)
    if "ro" in changes and "accepted_answers" not in changes and ex["type"] == "traduction_fr_ro":
        ex["accepted_answers"] = [changes["ro"]]
    return ex


def add_exercises(content_dir: Path, *exercises):
    path = content_dir / "exercises" / "R02.yaml"
    items = yaml.safe_load(path.read_text(encoding="utf-8"))
    items += list(exercises)
    v.dump_exercises(path, items)
    reg_path = content_dir / "registre_ids.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    reg["ro"]["exercises"] += [e["id"] for e in exercises if e["id"] not in reg["ro"]["exercises"]]
    reg_path.write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")


def messages(content_dir, ex_id="E09000", **kw):
    problems, reports, _ = v.validate(content_dir, **kw)
    assert problems == []
    return [i.message for i in reports[ex_id].issues], reports[ex_id]


class FakeSpell:
    def __init__(self, words):
        self.words = set(words)

    def lookup(self, w):
        return w in self.words


def fake_lexicon(extra_unknown=(), lemmas=None):
    content = v.load_content(ROOT / "content")
    known = set()
    for w in content["words"]:
        for f in list((w.get("forms") or {}).values()) + [w["lemma"]]:
            known.update(v.tokens(f))
    known -= set(extra_unknown)
    return Lexicon(FakeSpell(known), lemmas or {})


# --------------------------------------------------------------------------- le contenu réel passe

def test_le_contenu_reel_ne_leve_aucune_erreur():
    problems, reports, _ = v.validate(ROOT / "content")
    assert problems == []
    assert {i: [x.message for x in r.issues] for i, r in reports.items() if r.issues} == {}


def test_phrase_juste_sans_fausse_alerte(content):
    add_exercises(content, base_exercise())
    msgs, _ = messages(content)
    assert msgs == []


# --------------------------------------------------------------------------- vocabulaire

def test_mot_invente_refuse(content):
    add_exercises(content, base_exercise(ro="Băiatul citește o cartul."))
    msgs, _ = messages(content)
    assert any("« cartul » n'est pas dans le vocabulaire" in m for m in msgs)


def test_mot_pas_encore_introduit_refuse(content):
    words = content / "words.yaml"
    words.write_text(
        words.read_text(encoding="utf-8")
        + "- {id: W0900, lemma: copac, translations: [arbre], category: nom, gender: m, available_from_rule: R04, "
        "forms: {sg.indef: copac, sg.def: copacul}}\n",
        encoding="utf-8",
    )
    reg = json.loads((content / "registre_ids.json").read_text(encoding="utf-8"))
    reg["ro"]["words"].append("W0900")
    (content / "registre_ids.json").write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
    add_exercises(content, base_exercise(ro="Copacul citește."))
    msgs, _ = messages(content)
    assert any("« copacul » n'est disponible qu'à partir de R04" in m for m in msgs)


def test_variante_acceptee_aussi_controlee(content):
    add_exercises(content, base_exercise(accepted_answers=["Băiatul citește.", "Băiatul citeste."]))
    msgs, _ = messages(content)
    assert any("« citeste »" in m for m in msgs)


# --------------------------------------------------------------------------- règle visée

def test_regle_visee_absente(content):
    add_exercises(content, base_exercise(ro="Un băiat citește."))
    msgs, _ = messages(content)
    assert any("la règle visée (R02) n'apparaît pas" in m for m in msgs)


# --------------------------------------------------------------------------- accords et conjugaison

def test_article_indefini_et_genre(content):
    add_exercises(content, base_exercise(ro="Băiatul are un casă."))
    msgs, _ = messages(content)
    assert any("« un casă »" in m for m in msgs)


def test_article_indefini_feminin_juste(content):
    add_exercises(content, base_exercise(ro="Băiatul are o casă."))
    msgs, _ = messages(content)
    assert msgs == []


def test_adjectif_mal_accorde(content):
    add_exercises(content, base_exercise(ro="Cartea este nou."))
    msgs, _ = messages(content)
    assert any("l'adjectif « nou »" in m for m in msgs)


def test_adjectif_bien_accorde(content):
    add_exercises(content, base_exercise(ro="Cartea este nouă."))
    msgs, _ = messages(content)
    assert msgs == []


def test_nom_sujet_et_verbe_a_la_mauvaise_personne(content):
    add_exercises(content, base_exercise(ro="Băiatul citesc."))
    msgs, _ = messages(content)
    assert any("conjugaison : « băiatul citesc »" in m for m in msgs)


def test_pronom_et_verbe(content):
    words = content / "words.yaml"
    words.write_text(
        words.read_text(encoding="utf-8")
        + "- {id: W0901, lemma: eu, translations: [je], category: pronom, available_from_rule: R01, forms: {}}\n",
        encoding="utf-8",
    )
    reg = json.loads((content / "registre_ids.json").read_text(encoding="utf-8"))
    reg["ro"]["words"].append("W0901")
    (content / "registre_ids.json").write_text(json.dumps(reg, ensure_ascii=False), encoding="utf-8")
    add_exercises(content, base_exercise(ro="Eu citește cartea."))
    msgs, _ = messages(content)
    assert any("« eu citește »" in m for m in msgs)


def test_subjonctif_apres_sa():
    vocab = v.Vocabulary(
        [
            {"id": "W1", "lemma": "a merge", "category": "verbe", "available_from_rule": "R01",
             "forms": {"pres.3sg": "merge", "subj.3": "meargă"}},
            {"id": "W2", "lemma": "să", "category": "conjonction", "available_from_rule": "R05", "forms": {}},
        ],
        {},
    )
    wrong = v.ExerciseReport("x")
    v.check_agreement("Să merge.", vocab, wrong)
    assert any("après « să »" in i.message for i in wrong.issues)
    right = v.ExerciseReport("y")
    v.check_agreement("Să meargă.", vocab, right)
    assert right.issues == []


# --------------------------------------------------------------------------- cohérence des exercices

def test_trou_qui_ne_redonne_pas_la_phrase(content):
    add_exercises(content, base_exercise(type="phrase_a_trou", prompt="___ citește.", accepted_answers=["Casa"]))
    msgs, _ = messages(content)
    assert any("ne redonne pas la phrase" in m for m in msgs)


def test_etiquettes_differentes_de_la_phrase(content):
    add_exercises(
        content,
        base_exercise(type="remise_en_ordre", tokens=["Băiatul", "citește", "cartea"], accepted_answers=["Băiatul citește."]),
    )
    msgs, _ = messages(content)
    assert any("étiquettes" in m for m in msgs)


def test_deux_bons_choix(content):
    add_exercises(
        content,
        base_exercise(type="choix_multiple", prompt="___ citește.", choices=["Băiatul", "Băiat"],
                      accepted_answers=["Băiatul", "Băiat"]),
    )
    msgs, _ = messages(content)
    assert any("exactement un bon choix" in m for m in msgs)


def test_doublon(content):
    add_exercises(content, base_exercise(), base_exercise(id="E09001"))
    msgs, _ = messages(content, "E09001")
    assert any("doublon de E09000" in m for m in msgs)


def test_diacritiques_strict_exige_si_confusion(content):
    add_exercises(
        content,
        base_exercise(type="transformation", prompt="casa", ro="casă", fr="une maison",
                      word_ids=["W0002"], accepted_answers=["casă"]),
    )
    msgs, rep = messages(content)
    assert rep.needs_strict
    assert any("diacritics_strict" in m for m in msgs)


def test_diacritiques_pas_strict_si_forme_pas_encore_vue(content):
    # en R01, mașina (article défini) n'est pas encore enseigné : « masina » reste toléré
    add_exercises(content, base_exercise(rule_id="R01", type="traduction_fr_ro", ro="Am o mașină.",
                                         fr="J'ai une voiture.", word_ids=["W0010", "W0022", "W0049"],
                                         accepted_answers=["Am o mașină."]))
    _, rep = messages(content)
    assert not rep.needs_strict


def test_cedille_refusee(content):
    add_exercises(content, base_exercise(ro="Băiatul cite\u015fte."))
    problems, _, _ = v.validate(content)
    assert any("cédille" in p for p in problems)


# --------------------------------------------------------------------------- lexique de référence

def test_lexique_absent_donne_non_fait(content):
    add_exercises(content, base_exercise())
    _, rep = messages(content, lexicon=None)
    assert rep.lexicon == "non_fait"


def test_lexique_ok(content):
    add_exercises(content, base_exercise())
    _, rep = messages(content, lexicon=fake_lexicon(lemmas={"băiatul": "băiat", "citește": "citi"}))
    assert rep.lexicon == "ok"


def test_forme_absente_du_dictionnaire(content):
    add_exercises(content, base_exercise())
    _, rep = messages(content, lexicon=fake_lexicon(extra_unknown={"citește"}))
    assert rep.lexicon == "echec"
    assert any("citește" in n for n in rep.lexicon_notes)


def test_forme_rattachee_a_un_autre_mot(content):
    add_exercises(content, base_exercise())
    _, rep = messages(content, lexicon=fake_lexicon(lemmas={"băiatul": "bătaie", "citește": "citi"}))
    assert rep.lexicon == "echec"


def test_homographe_liste_accepte(content):
    # forme listée comme homographe (ex. « fete » : la table donne a făta) : acceptée
    add_exercises(content, base_exercise(ro="Băiatul citește."))
    (content / "lexique_homographes.yaml").write_text(
        "- {forme: băiatul, mot: băiat, table: bătaie, raison: test}\n", encoding="utf-8")
    _, rep = messages(content, lexicon=fake_lexicon(lemmas={"băiatul": "bătaie", "citește": "citi"}))
    assert rep.lexicon == "ok"
    # si la table change d'avis, l'exception ne s'applique plus
    _, rep = messages(content, lexicon=fake_lexicon(lemmas={"băiatul": "bătăuș", "citește": "citi"}))
    assert rep.lexicon == "echec"


# --------------------------------------------------------------------------- statut et écriture

def test_statut_valide_exige_le_relecteur():
    rep = v.ExerciseReport("x", lexicon="ok")
    assert v.decide_status({"status": "a_relire", "review": {"reviewer": "ok"}}, rep) == "valide"
    assert v.decide_status({"status": "valide", "review": {"reviewer": "doute"}}, rep) == "a_relire"
    assert v.decide_status({"status": "rejete", "review": {"reviewer": "ok"}}, rep) == "rejete"


def test_ecart_ou_echec_bloquent():
    ok_review = {"status": "valide", "review": {"reviewer": "ok"}}
    assert v.decide_status(ok_review, v.ExerciseReport("x", lexicon="echec")) == "a_relire"
    assert v.decide_status(ok_review, v.ExerciseReport("x", back_translation="ecart")) == "a_relire"
    assert v.decide_status({"status": "valide", "review": {"reviewer": "ok", "human": "a_corriger"}},
                           v.ExerciseReport("x")) == "a_relire"


def test_write_repasse_en_relecture_un_exercice_faux(content):
    add_exercises(content, base_exercise(ro="Băiatul citește o cartul."))
    _, reports, _ = v.validate(content)
    v.write_back(content, reports)
    items = yaml.safe_load((content / "exercises" / "R02.yaml").read_text(encoding="utf-8"))
    bad = next(e for e in items if e["id"] == "E09000")
    assert bad["status"] == "a_relire"
    assert any("cartul" in n for n in bad["review"]["notes"])
    # l'en-tête du fichier est conservé, et le contenu reste valide
    assert (content / "exercises" / "R02.yaml").read_text(encoding="utf-8").startswith("#")
    problems, _, _ = v.validate(content)
    assert problems == []


def test_mode_rapide_bloque_une_erreur(content, monkeypatch, capsys):
    add_exercises(content, base_exercise(ro="Băiatul citește o cartul."))
    monkeypatch.setattr(sys, "argv", ["validate.py", "--content", str(content), "--quick", "x"])
    assert v.main() == 1
    assert "cartul" in capsys.readouterr().err


# --------------------------------------------------------------------------- formes selon la règle, doi/două, pronoms

def small_vocab():
    return v.Vocabulary(
        [
            {"id": "W1", "lemma": "casă", "category": "nom", "gender": "f", "available_from_rule": "R01",
             "forms": {"sg.indef": "casă", "sg.def": "casa", "pl.indef": "case", "pl.def": "casele"}},
            {"id": "W2", "lemma": "câine", "category": "nom", "gender": "m", "available_from_rule": "R01",
             "forms": {"sg.indef": "câine", "sg.def": "câinele", "pl.indef": "câini", "pl.def": "câinii"}},
            {"id": "W3", "lemma": "doi", "category": "numeral", "available_from_rule": "R03",
             "forms": {"m.pl": "doi", "f.pl": "două"}},
            {"id": "W4", "lemma": "obosit", "category": "adjectif", "available_from_rule": "R01",
             "forms": {"m.sg": "obosit", "f.sg": "obosită", "m.pl": "obosiți", "f.pl": "obosite"}},
            {"id": "W5", "lemma": "ea", "category": "pronom", "available_from_rule": "R01", "forms": {}},
            {"id": "W6", "lemma": "și", "category": "conjonction", "available_from_rule": "R01", "forms": {}},
        ],
        {"R01": 1, "R02": 2, "R03": 3},
    )


def test_forme_definie_pas_avant_r02():
    vocab = small_vocab()
    assert vocab.analyses("casă", 1)
    assert not vocab.analyses("casa", 1)
    assert vocab.analyses("casa", 2)
    assert not vocab.analyses("case", 2)
    assert vocab.analyses("case", 3)


def check(sentence):
    rep = v.ExerciseReport("x")
    v.check_agreement(sentence, small_vocab(), rep)
    return [i.message for i in rep.issues]


def test_doi_et_doua():
    assert check("doi câini") == []
    assert check("două case") == []
    assert any("doi" in m for m in check("doi case"))
    assert any("două" in m for m in check("două câini"))


def test_adjectif_apres_pronom():
    assert check("Ea este obosită.") == []
    assert any("obosit" in m for m in check("Ea este obosit."))


def test_adjectif_apres_coordination_non_verifie():
    assert check("Câinele și casa sunt obosiți.") == []


# --------------------------------------------------------------------------- leçons R06 à R09

def real_vocab():
    content = v.load_content(ROOT / "content")
    return v.Vocabulary(content["words"], {r["id"]: r["order"] for r in content["rules"]})


def check_real(sentence, order=9):
    rep = v.ExerciseReport("x")
    v.check_agreement(sentence, real_vocab(), rep, order)
    return [i.message for i in rep.issues]


def detect(rule_id, sentence, order=9):
    vocab = real_vocab()
    toks = v.subtokens(sentence)
    return v.detect_rule(rule_id, [vocab.analyses(t, order) or vocab.analyses(t) for t in toks], toks)


def test_mots_a_trait_d_union_coupes():
    assert v.subtokens("N-am văzut-o.") == ["n", "am", "văzut", "o"]
    assert v.tokens("N-am văzut-o.") == ["n-am", "văzut-o"]


def test_possessifs_justes():
    for s in ("Mama mea este acasă.", "Copiii mei dorm.", "Telefoanele mele sunt noi.", "Casa ei este mare.",
              "Prietenii noștri vin mâine.", "Unde sunt cheile tale?"):
        assert check_real(s) == [], s
        assert detect("R06", s), s


def test_possessifs_faux():
    assert any("meu" in m and "accord" in m for m in check_real("Mama meu este acasă."))
    assert any("possessif" in m for m in check_real("Mea mama este acasă."))
    assert any("possessif" in m for m in check_real("Mamă mea este acasă."))
    assert any("mei" in m or "meu" in m for m in check_real("Copiii meu dorm."))


def test_casa_ei_n_est_pas_un_sujet():
    # « ei » après un nom défini est un possessif : pas d'accord sujet-verbe ni d'adjectif au pluriel
    assert check_real("Casa ei este mare.") == []
    assert check_real("Ei sunt acasă.") == []


def test_passe_compose_juste():
    for s in ("Ieri am lucrat mult.", "Ea a venit acasă.", "Noi am mâncat.", "Voi ați fost la bunici?",
              "N-am văzut filmul.", "Copiii au mâncat tot."):
        assert check_real(s) == [], s
        assert detect("R07", s), s


def test_passe_compose_faux():
    assert not detect("R07", "Sunt mers acasă.")
    assert not detect("R07", "El are lucrat.")
    assert not detect("R07", "Noi avem mâncat.")
    assert any("conjugaison" in m for m in check_real("Ea am venit."))


def test_futur_juste():
    for s in ("Mâine o să plouă.", "Copiii o să doarmă la bunica.", "Vom vorbi mâine.", "Voi merge mâine.",
              "El va veni diseară."):
        assert check_real(s) == [], s
        assert detect("R08", s), s


def test_futur_faux():
    assert any("subjonctif" in m for m in check_real("El o să merge."))
    assert any("subjonctif" in m for m in check_real("O să sunt acasă."))
    assert not detect("R08", "Voi să merg.")


def test_pronoms_complements_justes():
    for s in ("Te sun mâine.", "O văd pe mama.", "Nu-l găsesc.", "L-am văzut ieri.", "Am văzut-o ieri.",
              "Vreau să te văd.", "Vreau să-l văd.", "El ne ajută mult."):
        assert check_real(s) == [], s
        assert detect("R09", s), s


def test_pronoms_complements_faux():
    assert not detect("R09", "Iubesc te.")
    assert any("après le participe" in m for m in check_real("O am văzut."))
    # « o » article ou futur n'est pas un pronom complément
    assert not detect("R09", "Am o casă.")
    assert not detect("R09", "O să plouă.")


def test_forme_elidee_pas_avant_sa_regle():
    vocab = real_vocab()
    assert not vocab.analyses("l", 8) and vocab.analyses("l", 9)
    assert not vocab.analyses("văzut", 6) and vocab.analyses("văzut", 7)


def test_phrases_separees_controlees_a_part():
    assert check_real("Mama? Am văzut-o ieri.") == []
    assert any("conjugaison" in m for m in check_real("Mama am venit."))


def test_trou_controle_dans_sa_phrase():
    ex = {"type": "phrase_a_trou", "ro": "Sora ta este acasă.", "prompt": "Sora ___ este acasă.", "accepted_answers": ["ta"]}
    assert v.romanian_sentences(ex) == ["Sora ta este acasă.", "Sora ta este acasă."]
