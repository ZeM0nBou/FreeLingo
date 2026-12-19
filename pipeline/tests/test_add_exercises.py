"""Brouillons compacts → exercices complets (pipeline/add_exercises.py)."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
import langs  # noqa: E402
import validate as v  # noqa: E402

ro = langs.load("ro")


@pytest.fixture
def content(tmp_path):
    """Copie de content/ ; renvoie le dossier du cours de roumain."""
    dst = tmp_path / "content"
    shutil.copytree(ROOT / "content", dst)
    return dst / "ro"


def run(content, draft, tmp_path):
    f = tmp_path / "brouillon.yaml"
    f.write_text(yaml.safe_dump(draft, allow_unicode=True), encoding="utf-8")
    return subprocess.run([sys.executable, str(ROOT / "pipeline" / "add_exercises.py"), str(f), "--content", str(content.parent)],
                          capture_output=True, text=True)


def test_brouillon_developpe(content, tmp_path):
    before = json.loads((content / "registre_ids.json").read_text(encoding="utf-8"))["exercises"]
    draft = {"rule": "R02", "exercises": [
        {"t": "choix", "ro": "Câinele doarme acasă.", "fr": "Le chien dort à la maison.", "gap": "Câinele",
         "wrong": ["Câinul", "Câine"], "ins": "Choisis « le chien ».", "ex": "câine + le"},
        {"t": "ordre", "target": "Băiatul citește o carte.", "tr": "Le garçon lit un livre.", "ex": "ordre simple"},
        {"t": "vers_source", "target": "Fata doarme.", "tr": "La fille dort.", "also": ["La jeune fille dort."], "ex": "fată → fata"},
    ]}
    r = run(content, draft, tmp_path)
    assert r.returncode == 0, r.stderr
    reg = json.loads((content / "registre_ids.json").read_text(encoding="utf-8"))["exercises"]
    assert len(reg) == len(before) + 3
    items = {e["id"]: e for e in yaml.safe_load((content / "exercises" / "R02.yaml").read_text(encoding="utf-8"))}
    choix, ordre, ro_fr = (items[i] for i in reg[-3:])
    assert choix["prompt"] == "___ doarme acasă." and sorted(choix["choices"]) == ["Câine", "Câinele", "Câinul"]
    assert choix["accepted_answers"] == ["Câinele"] and choix["status"] == "a_relire"
    assert choix["review"]["reviewer"] == "non_fait"
    assert ordre["tokens"] == ["Băiatul", "citește", "o", "carte"]
    assert ordre["instruction"] == "Remets les mots dans l'ordre pour dire « Le garçon lit un livre »."
    assert ro_fr["accepted_answers"] == ["La fille dort.", "La jeune fille dort."]
    assert ro_fr["type"] == "traduction_cible_source" and ro_fr["target"] == "Fata doarme."
    assert set(ordre["word_ids"]) >= {"W0001", "W0003", "W0004"}
    problems, reports, _ = v.validate(content)
    assert problems == []
    assert all(not reports[i].issues for i in reg[-3:])


def test_trou_absent_refuse(content, tmp_path):
    draft = {"rule": "R02", "exercises": [
        {"t": "trou", "ro": "Fata doarme.", "fr": "La fille dort.", "gap": "Casa", "ins": "x", "ex": "y"}]}
    r = run(content, draft, tmp_path)
    assert r.returncode == 1 and "une seule fois" in r.stderr


def test_variantes_derivees():
    import add_exercises as a  # noqa: F401
    assert ro.derived_variants("Eu sunt acasă.") == ["Eu sunt acasă.", "Sunt acasă."]
    assert ro.derived_variants("Ea este obosită.") == ["Ea este obosită.", "Este obosită.", "Ea e obosită.", "E obosită."]
    assert ro.derived_variants("Casa este mare.") == ["Casa este mare.", "Casa e mare."]
    assert ro.derived_variants("Eu lucrez.") == ["Eu lucrez.", "Lucrez."]
    assert ro.derived_variants("Mama nu este acasă.") == ["Mama nu este acasă.", "Mama nu e acasă."]


def test_formes_contractees_et_pleines():
    import add_exercises as ae
    assert "Nu am văzut filmul." in ro.derived_variants("N-am văzut filmul.")
    assert "N-am văzut filmul." in ro.derived_variants("Nu am văzut filmul.")
    assert "Nu îl găsesc." in ro.derived_variants("Nu-l găsesc.")
    assert "Vreau să-l văd." in ro.derived_variants("Vreau să îl văd.")
    # « nu » suivi d'un autre mot ne change pas
    assert ro.derived_variants("Nu merg.") == ["Nu merg."]


def test_voi_auxiliaire_du_futur_jamais_omis():
    import add_exercises as ae
    assert ro.derived_variants("Voi veni la tine.") == ["Voi veni la tine."]
    assert "Ați fost acolo?" in ro.derived_variants("Voi ați fost acolo?")
    assert "Mergeți acasă." in ro.derived_variants("Voi mergeți acasă.")
