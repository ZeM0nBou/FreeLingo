"""Tests de pipeline/build.py : construction du bundle lu par l'appli."""

import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import BuildError, build  # noqa: E402
from schemas_util import ROOT, errors  # noqa: E402


@pytest.fixture
def content_copy(tmp_path):
    dst = tmp_path / "content"
    shutil.copytree(ROOT / "content", dst)
    return dst


def exercises_file(content_dir):
    return content_dir / "exercises" / "R02.yaml"


def edit_exercises(content_dir, fn):
    path = exercises_file(content_dir)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_le_contenu_du_depot_se_construit(content_copy, tmp_path):
    bundle = build(content_copy, tmp_path / "out.json")
    assert errors("content-bundle", bundle) == []
    assert (tmp_path / "out.json").exists()


def test_seuls_les_exercices_valides_sont_publies_sans_relecture(content_copy, tmp_path):
    source = [e for f in sorted((content_copy / "exercises").glob("*.yaml"))
              for e in yaml.safe_load(f.read_text(encoding="utf-8"))]
    bundle = build(content_copy, tmp_path / "out.json")
    published = {e["id"] for e in bundle["exercises"]}
    assert published == {e["id"] for e in source if e["status"] == "valide"}
    assert all("review" not in e for e in bundle["exercises"])
    assert "E00009" not in published  # encore à relire


def test_version_stable_si_le_contenu_ne_change_pas(content_copy, tmp_path):
    a = build(content_copy, tmp_path / "a.json")
    b = build(content_copy, tmp_path / "b.json")
    assert a["content_version"] == b["content_version"]


def test_cedille_refusee(content_copy, tmp_path):
    edit_exercises(content_copy, lambda d: d[0].update(fr=d[0]["fr"], ro="Băiatul cite\u015fte."))
    with pytest.raises(BuildError, match="cédille"):
        build(content_copy, tmp_path / "out.json")


def test_id_en_double_refuse(content_copy, tmp_path):
    edit_exercises(content_copy, lambda d: d.append(dict(d[0])))
    with pytest.raises(BuildError, match="id en double"):
        build(content_copy, tmp_path / "out.json")


def test_exercice_invalide_refuse(content_copy, tmp_path):
    edit_exercises(content_copy, lambda d: d[0].pop("accepted_answers"))
    with pytest.raises(BuildError, match="E00001"):
        build(content_copy, tmp_path / "out.json")


def test_id_absent_du_registre_refuse(content_copy, tmp_path):
    def add(d):
        new = dict(d[0])
        new["id"] = "E99999"
        d.append(new)

    edit_exercises(content_copy, add)
    with pytest.raises(BuildError, match="E99999 : id absent"):
        build(content_copy, tmp_path / "out.json")
