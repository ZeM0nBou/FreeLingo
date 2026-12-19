"""Tests de la page de relecture, de la relecture des retours et de la contre-traduction."""

import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apply_review  # noqa: E402
import review_page  # noqa: E402
from back_translate import BackTranslator, similarity  # noqa: E402
from build import load_content  # noqa: E402
from schemas_util import ROOT  # noqa: E402


@pytest.fixture
def content(tmp_path):
    """Copie du cours de roumain ; renvoie son dossier."""
    dst = tmp_path / "content" / "ro"
    shutil.copytree(ROOT / "content" / "ro", dst)
    return dst


def exercise(content_dir, ex_id):
    items = yaml.safe_load((content_dir / "exercises" / "R02.yaml").read_text(encoding="utf-8"))
    return next(e for e in items if e["id"] == ex_id)


def feedback(items):
    return {"format": "freelingo-relecture", "schema_version": 2, "language": "ro",
            "exported_at": "2026-12-18T10:00:00.000Z", "items": items}


# --------------------------------------------------------------------------- page de relecture

def test_page_contient_les_exercices_et_echappe_le_html(content):
    data = review_page.page_data(load_content(content))
    assert {it["id"] for it in data["items"]} >= {"E00001", "E00009"}
    assert data["name"] == "Roumain" and data["source_language"] == "fr"
    data["items"][0]["target"] = "</script><script>alert(1)</script>"
    page = review_page.render(data)
    assert "</script><script>alert(1)" not in page
    assert 'name="robots" content="noindex' in page


# --------------------------------------------------------------------------- retours humains

def test_retour_a_corriger_repasse_en_relecture(content):
    ro = exercise(content, "E00002")["target"]
    log = apply_review.apply(
        feedback([{"exercise_id": "E00002", "verdict": "a_corriger", "target": ro, "comment": "On dirait plutôt…"}]), content)
    ex = exercise(content, "E00002")
    assert ex["status"] == "a_relire"
    assert ex["review"]["human"] == "a_corriger"
    assert any("On dirait plutôt" in n for n in ex["review"]["notes"])
    assert "a_relire" in log[0]


def test_retour_correct(content):
    ro = exercise(content, "E00002")["target"]
    apply_review.apply(feedback([{"exercise_id": "E00002", "verdict": "ok", "target": ro}]), content)
    ex = exercise(content, "E00002")
    assert ex["review"]["human"] == "ok"
    assert ex["status"] == "valide"


def test_ancien_fichier_de_retours_avec_ro_accepte(content):
    # fichiers exportés avant le passage à plusieurs langues : la phrase relue est dans « ro »
    ro = exercise(content, "E00002")["target"]
    old = feedback([{"exercise_id": "E00002", "verdict": "ok", "ro": ro}])
    old["schema_version"] = 1
    apply_review.apply(old, content)
    assert exercise(content, "E00002")["review"]["human"] == "ok"


def test_page_de_relecture_par_cours(tmp_path, monkeypatch):
    out = tmp_path / "relecture"
    monkeypatch.setattr(sys, "argv", ["review_page.py", "--out", str(out)])
    assert review_page.main() == 0
    assert (out / "ro" / "index.html").is_file()
    assert 'href="ro/"' in (out / "index.html").read_text(encoding="utf-8")


def test_retour_sur_une_phrase_modifiee_ignore(content):
    log = apply_review.apply(
        feedback([{"exercise_id": "E00002", "verdict": "a_corriger", "target": "Une ancienne phrase."}]), content)
    assert exercise(content, "E00002")["status"] == "valide"
    assert "ignoré" in log[0]


def test_fichier_de_retours_invalide(content):
    with pytest.raises(apply_review.ReviewError):
        apply_review.apply({"format": "autre"}, content)


# --------------------------------------------------------------------------- contre-traduction

class FakeProvider:
    name = "faux"

    def __init__(self, answers):
        self.answers = answers
        self.calls = 0

    def translate(self, text, source="ro", target="fr"):
        self.calls += 1
        self.pair = (source, target)
        if isinstance(self.answers, Exception):
            raise self.answers
        return self.answers[text]


def translator(tmp_path, provider, limit=1000):
    return BackTranslator(provider, tmp_path / "cache", limit, now=lambda: datetime(2026, 12, 1, tzinfo=timezone.utc))


def test_sans_fournisseur_non_fait(tmp_path):
    assert BackTranslator.from_env({}, tmp_path).check("Casa este mare.", "La maison est grande.").status == "non_fait"


def test_traduction_proche_ok(tmp_path):
    bt = translator(tmp_path, FakeProvider({"Casa este mare.": "La maison est grande."}))
    assert bt.check("Casa este mare.", "La maison est grande.").status == "ok"


def test_contresens_donne_ecart(tmp_path):
    bt = translator(tmp_path, FakeProvider({"Casa este mare.": "La mer est chaude."}))
    res = bt.check("Casa este mare.", "La maison est grande.")
    assert res.status == "ecart"
    assert "La mer est chaude" in res.note


def test_cache_evite_un_second_appel(tmp_path):
    p = FakeProvider({"Casa este mare.": "La maison est grande."})
    translator(tmp_path, p).check("Casa este mare.", "La maison est grande.")
    translator(tmp_path, p).check("Casa este mare.", "La maison est grande.")
    assert p.calls == 1


def test_plafond_mensuel(tmp_path):
    bt = translator(tmp_path, FakeProvider({"Casa este mare.": "La maison est grande."}), limit=5)
    res = bt.check("Casa este mare.", "La maison est grande.")
    assert res.status == "non_fait" and "plafond" in res.note


def test_traducteur_en_panne_non_fait(tmp_path):
    bt = translator(tmp_path, FakeProvider(OSError("réseau")))
    assert bt.check("Casa este mare.", "La maison est grande.").status == "non_fait"


def test_similarite_ignore_les_petits_mots_et_les_accents():
    assert similarity("Le garçon lit un livre.", "Le garcon lit le livre") == 1.0
    assert similarity("La maison est grande.", "Le chien dort.") == 0.0


def test_autre_paire_de_langues_cache_separe(tmp_path):
    p = FakeProvider({"Casa este mare.": "The house is big."})
    bt = translator(tmp_path, p)
    assert bt.check("Casa este mare.", "The house is big.", "ro", "en").status == "ok"
    assert p.pair == ("ro", "en")
    # la paire roumain → français ne réutilise pas la traduction anglaise
    p.answers = {"Casa este mare.": "La maison est grande."}
    assert bt.check("Casa este mare.", "La maison est grande.").status == "ok"
    assert p.calls == 2
