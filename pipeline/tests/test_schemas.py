"""Vérifie que les schémas JSON sont valides et qu'ils acceptent / rejettent ce qu'il faut."""

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas"
FIXTURES = Path(__file__).parent / "fixtures"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _registry() -> Registry:
    resources = []
    for f in SCHEMAS.glob("*.schema.json"):
        schema = _load(f)
        resources.append((schema["$id"], Resource.from_contents(schema)))
    return Registry().with_resources(resources)


REGISTRY = _registry()


def validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(
        _load(SCHEMAS / f"{name}.schema.json"),
        registry=REGISTRY,
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )


def errors(name: str, data) -> list[str]:
    return [e.message for e in validator(name).iter_errors(data)]


@pytest.fixture
def rule():
    return _load(FIXTURES / "rule_valid.json")


@pytest.fixture
def words():
    return _load(FIXTURES / "words_valid.json")


@pytest.fixture
def exercises():
    return _load(FIXTURES / "exercises_valid.json")


@pytest.fixture
def glossary():
    return _load(FIXTURES / "glossary_valid.json")


@pytest.fixture
def progress():
    return _load(FIXTURES / "progress_valid.json")


def bundle(rule, words, exercises, glossary=()):
    valid_only = []
    for ex in exercises:
        if ex["status"] == "valide":
            ex = copy.deepcopy(ex)
            ex.pop("review", None)
            valid_only.append(ex)
    return {
        "format": "freelingo-content",
        "schema_version": 2,
        "language": "ro",
        "course": {"language": "ro", "source_language": "fr", "name": "Roumain", "speech_lang": "ro-RO",
                   "keyboard": ["ă", "â", "î", "ș", "ț"]},
        "content_version": "test",
        "generated_at": "2026-12-18T10:00:00Z",
        "rules": [rule],
        "words": words,
        "exercises": valid_only,
        "glossary": list(glossary),
    }


# --- Les schémas eux-mêmes -------------------------------------------------


@pytest.mark.parametrize("path", sorted(SCHEMAS.glob("*.schema.json")), ids=lambda p: p.name)
def test_schema_is_valid_draft_2020_12(path):
    Draft202012Validator.check_schema(_load(path))


# --- Données valides --------------------------------------------------------


def test_valid_rule(rule):
    assert errors("rule", rule) == []


def test_valid_words(words):
    for w in words:
        assert errors("word", w) == [], w["id"]


def test_valid_exercises(exercises):
    for ex in exercises:
        assert errors("exercise", ex) == [], ex["id"]


def test_valid_bundle(rule, words, exercises, glossary):
    assert errors("content-bundle", bundle(rule, words, exercises, glossary)) == []


def test_valid_glossary(glossary):
    for entry in glossary:
        assert errors("glossary", entry) == [], entry["id"]


def test_valid_progress(progress):
    assert errors("progress-export", progress) == []


# --- Données volontairement fausses ----------------------------------------


def test_rule_needs_exactly_five_examples(rule):
    rule["examples"] = rule["examples"][:4]
    assert errors("rule", rule)
    rule["examples"] = rule["examples"] * 2
    assert errors("rule", rule)


def test_rule_id_format(rule):
    rule["id"] = "R2"
    assert errors("rule", rule)


def test_noun_requires_gender(words):
    noun = words[0]
    del noun["gender"]
    assert errors("word", noun)


def test_verb_must_not_have_gender(words):
    verb = words[2]
    verb["gender"] = "m"
    assert errors("word", verb)


def test_bad_gender_value(words):
    words[0]["gender"] = "x"
    assert errors("word", words[0])


def test_exercise_unknown_status(exercises):
    exercises[0]["status"] = "ok"
    assert errors("exercise", exercises[0])


def test_exercise_needs_an_accepted_answer(exercises):
    exercises[0]["accepted_answers"] = []
    assert errors("exercise", exercises[0])


def test_gap_exercise_needs_a_gap(exercises):
    exercises[0]["prompt"] = "Casa este mare."
    assert errors("exercise", exercises[0])


def test_multiple_choice_needs_choices(exercises):
    del exercises[2]["choices"]
    assert errors("exercise", exercises[2])


def test_ordering_needs_tokens(exercises):
    del exercises[3]["tokens"]
    assert errors("exercise", exercises[3])


def test_exercise_rejects_unknown_field(exercises):
    exercises[0]["phrase"] = "x"
    assert errors("exercise", exercises[0])


def test_bundle_rejects_non_valid_exercise(rule, words, exercises):
    b = bundle(rule, words, exercises)
    b["exercises"].append({**exercises[1]})  # statut a_relire
    assert errors("content-bundle", b)


def test_bundle_rejects_review_data(rule, words, exercises):
    b = bundle(rule, words, exercises)
    b["exercises"][0]["review"] = {"lexicon": "ok"}
    assert errors("content-bundle", b)


def test_progress_rejects_unknown_error_type(progress):
    progress["answers"][0]["error_type"] = "faute"
    assert errors("progress-export", progress)


def test_progress_review_of_must_be_an_exercise_id(progress):
    progress["answers"][-1]["review_of"] = "R02"
    assert errors("progress-export", progress)


def test_progress_rejects_bad_date(progress):
    progress["answers"][0]["date"] = "hier"
    assert errors("progress-export", progress)


def test_progress_requires_format_marker(progress):
    progress["format"] = "autre-appli"
    assert errors("progress-export", progress)


def test_bundle_requires_language(rule, words, exercises):
    b = bundle(rule, words, exercises)
    del b["language"]
    assert errors("content-bundle", b)
    b["language"] = "Roumain"
    assert errors("content-bundle", b)


def test_answer_requires_language(progress):
    del progress["answers"][0]["language"]
    assert errors("progress-export", progress)


def test_card_requires_language(progress):
    del progress["cards"][0]["language"]
    assert errors("progress-export", progress)


def test_unknown_register_rejected(exercises):
    exercises[0]["register"] = "argot"
    assert errors("exercise", exercises[0])


def test_pronunciation_needs_all_fields(rule):
    del rule["pronunciation"][0]["ipa"]
    assert errors("rule", rule)


def test_more_tables_accepted(rule):
    rule["more_tables"] = [{"caption": "Féminin", "headers": ["Singulier", "Pluriel"], "rows": [["casă", "case"]]}]
    assert errors("rule", rule) == []


def test_more_tables_need_rows(rule):
    rule["more_tables"] = [{"headers": ["Singulier", "Pluriel"], "rows": []}]
    assert errors("rule", rule)


def test_target_columns_accepted(rule):
    rule["forms_table"]["target_columns"] = [0, 2]
    assert errors("rule", rule) == []


def test_target_columns_must_be_indexes(rule):
    rule["forms_table"]["target_columns"] = ["a"]
    assert errors("rule", rule)


# --- Cours (langue.yaml) et liste des cours ---------------------------------


def test_le_cours_de_roumain_est_valide():
    import yaml

    course = yaml.safe_load((Path(__file__).resolve().parents[2] / "content" / "ro" / "langue.yaml").read_text(encoding="utf-8"))
    assert errors("course", course) == []


def test_cours_sans_langue_source_refuse():
    assert errors("course", {"language": "es", "name": "Espagnol", "speech_lang": "es-ES"})


def test_ancien_nom_de_champ_ro_refuse(exercises):
    ex = copy.deepcopy(exercises[0])
    ex["ro"] = ex.pop("target")
    assert errors("exercise", ex)


def test_bundle_sans_cours_refuse(rule, words, exercises):
    b = bundle(rule, words, exercises)
    b.pop("course")
    assert errors("content-bundle", b)
