"""Tests de pipeline/build.py : construction du bundle lu par l'appli."""

import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import BuildError, build, build_course  # noqa: E402
from schemas_util import ROOT, errors  # noqa: E402


@pytest.fixture
def content_copy(tmp_path):
    """Copie de content/ ; renvoie le dossier du cours de roumain."""
    dst = tmp_path / "content"
    shutil.copytree(ROOT / "content", dst)
    return dst / "ro"


def exercises_file(content_dir):
    return content_dir / "exercises" / "R02.yaml"


def one(course_dir, out_dir):
    return build_course(course_dir, out_dir)


def edit_exercises(content_dir, fn):
    path = exercises_file(content_dir)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_le_contenu_du_depot_se_construit(content_copy, tmp_path):
    bundles = build(content_copy.parent, tmp_path / "out")
    ro = next(b for b in bundles if b["language"] == "ro")
    assert errors("content-bundle", ro) == []
    assert ro["course"]["source_language"] == "fr" and ro["schema_version"] == 2
    assert (tmp_path / "out" / "ro.json").exists()
    index = yaml.safe_load((tmp_path / "out" / "index.json").read_text(encoding="utf-8"))
    assert errors("courses-index", index) == []
    assert [c["language"] for c in index["courses"]] == ["ro"]


def test_un_cours_sans_exercice_publie_n_est_pas_liste(content_copy, tmp_path):
    new = content_copy.parent / "es"
    (new / "rules").mkdir(parents=True)
    (new / "langue.yaml").write_text("language: es\nsource_language: fr\nname: Espagnol\nspeech_lang: es-ES\n", encoding="utf-8")
    (new / "registre_ids.json").write_text('{"rules": [], "words": [], "exercises": []}', encoding="utf-8")
    bundles = build(content_copy.parent, tmp_path / "out")
    assert sorted(b["language"] for b in bundles) == ["es", "ro"]
    index = yaml.safe_load((tmp_path / "out" / "index.json").read_text(encoding="utf-8"))
    assert [c["language"] for c in index["courses"]] == ["ro"]


def test_dossier_et_langue_doivent_correspondre(content_copy, tmp_path):
    p = content_copy / "langue.yaml"
    p.write_text(p.read_text(encoding="utf-8").replace("language: ro", "language: es"), encoding="utf-8")
    with pytest.raises(BuildError, match="nom du dossier"):
        one(content_copy, tmp_path / "out")


def test_seuls_les_exercices_valides_sont_publies_sans_relecture(content_copy, tmp_path):
    source = [e for f in sorted((content_copy / "exercises").glob("*.yaml"))
              for e in yaml.safe_load(f.read_text(encoding="utf-8"))]
    bundle = one(content_copy, tmp_path / "out")
    published = {e["id"] for e in bundle["exercises"]}
    assert published == {e["id"] for e in source if e["status"] == "valide"}
    assert all("review" not in e for e in bundle["exercises"])
    assert "E00009" not in published  # encore à relire


def test_version_stable_si_le_contenu_ne_change_pas(content_copy, tmp_path):
    a = one(content_copy, tmp_path / "a")
    b = one(content_copy, tmp_path / "b")
    assert a["content_version"] == b["content_version"]


def test_cedille_refusee(content_copy, tmp_path):
    edit_exercises(content_copy, lambda d: d[0].update(target="Băiatul cite\u015fte."))
    with pytest.raises(BuildError, match="interdit « ş »"):
        one(content_copy, tmp_path / "out")


def test_id_en_double_refuse(content_copy, tmp_path):
    edit_exercises(content_copy, lambda d: d.append(dict(d[0])))
    with pytest.raises(BuildError, match="id en double"):
        one(content_copy, tmp_path / "out")


def test_exercice_invalide_refuse(content_copy, tmp_path):
    edit_exercises(content_copy, lambda d: d[0].pop("accepted_answers"))
    with pytest.raises(BuildError, match="E00001"):
        one(content_copy, tmp_path / "out")


def test_id_absent_du_registre_refuse(content_copy, tmp_path):
    def add(d):
        new = dict(d[0])
        new["id"] = "E99999"
        d.append(new)

    edit_exercises(content_copy, add)
    with pytest.raises(BuildError, match="E99999 : id absent"):
        one(content_copy, tmp_path / "out")
