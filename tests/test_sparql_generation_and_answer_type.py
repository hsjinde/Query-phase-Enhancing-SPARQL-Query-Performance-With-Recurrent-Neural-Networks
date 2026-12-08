"""SPARQLgeneration 的類別三元組（FunB / Funb）與 Who 問句類別的迴歸測試。"""
import pytest

from SPARQLgeneration import SPARQLgeneration, split_uris, tolerance_queries  # noqa: E402
from AnswerTypeExtractor import AnswerTypeExtractor  # noqa: E402


def _generator(class_map, class_phrases):
    gen = SPARQLgeneration()
    gen.Class = class_map
    gen.C = list(class_phrases)
    gen.E = []
    return gen


@pytest.mark.parametrize("value, expected", [
    ("<http://dbpedia.org/ontology/City>@", ["<http://dbpedia.org/ontology/City>"]),
    ("<a>@<b>@", ["<a>", "<b>"]),
    ("?C@", ["?C"]),
    ("?C", ["?C"]),       # 舊版 classExtracting 寫入的值，以前會變成空清單
    ("", []),
    (None, []),
])
def test_split_uris(value, expected):
    assert split_uris(value) == expected


def test_funb_builds_variable_class_triple_when_class_not_found():
    gen = _generator({"thing": "?C@"}, ["thing"])
    assert gen.FunB() == ["?ans rdf:type ?C."]
    assert gen.C == []


def test_funb_still_handles_legacy_value_without_trailing_at():
    gen = _generator({"thing": "?C"}, ["thing"])
    assert gen.FunB() == ["?ans rdf:type ?C."]


def test_funb_uses_first_class_phrase_and_consumes_it():
    gen = _generator({"city": "<dbo:City>@", "river": "<dbo:River>@"}, ["city", "river"])

    assert gen.FunB() == ["?ans rdf:type <dbo:City>."]
    assert gen.C == ["river"]
    assert gen.FunB() == ["?ans rdf:type <dbo:River>."]
    assert gen.C == []


def test_lowercase_b_uses_intermediate_variable():
    gen = _generator({"city": "<dbo:City>@<dbo:Town>@"}, ["city"])
    assert gen.Funb() == ["?x rdf:type <dbo:City>.", "?x rdf:type <dbo:Town>."]


def test_who_question_checks_dbpedia_organisation_class(monkeypatch):
    at = AnswerTypeExtractor()
    at.answerTypeExtracting(["who"], "who founded it")
    queries = []
    monkeypatch.setattr(at, "executeSparql", lambda target, spo: queries.append(spo))

    at.filterAnswer(["http://dbpedia.org/resource/Microsoft"])

    joined = " ".join(queries)
    assert "dbo:Organisation" in joined
    assert "dbo:Organization" not in joined


def test_tolerance_keeps_only_triples_with_answer_variable():
    triples = [
        "<s> <p> ?ans.",
        "<s> <p> ?x.",
        "?x <q> <o>.",
        "<s> <p> ?ans.",
    ]
    assert tolerance_queries(triples) == ["<s> <p> ?ans."]
