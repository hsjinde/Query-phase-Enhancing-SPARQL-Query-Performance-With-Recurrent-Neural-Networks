"""QuestionUtils 與 DBpediaQueries 純邏輯部分（不連 DBpedia）的測試。"""
import pytest

from QuestionUtils import strip_trailing_punctuation
from DBpediaQueries import DBpediaQueries


@pytest.mark.parametrize("question, expected", [
    ("Who is the wife of Barack Obama?", "Who is the wife of Barack Obama"),
    ("Who is the wife of Barack Obama", "Who is the wife of Barack Obama"),  # 以前會變成 "Obam"
    ("List all rivers.", "List all rivers"),
    ("Is Berlin a city ? ", "Is Berlin a city"),
    ("", ""),
])
def test_strip_trailing_punctuation(question, expected):
    assert strip_trailing_punctuation(question) == expected


R = "http://dbpedia.org/resource/"
REDIRECT = "<http://dbpedia.org/ontology/wikiPageRedirects>"
DISAMBIG = "<http://dbpedia.org/ontology/wikiPageDisambiguates>"


class FakeDBpedia(DBpediaQueries):
    """把 executeSparql 換成查本地的假圖，結果放進同一個暫存。"""

    GRAPH = {
        (R + "Obama", REDIRECT): [R + "Barack_Obama"],
        (R + "Mercury", DISAMBIG): [R + "Mercury_(planet)", R + "Mercury_(element)"],
    }

    def executeSparql(self, target, spo):
        subject, predicate, _ = spo.rstrip(".").split(" ", 2)
        self.getQueryResult().extend(self.GRAPH.get((subject.strip("<>"), predicate), []))


@pytest.fixture
def dbq():
    db = FakeDBpedia()
    db.clearResult()
    yield db
    db.clearResult()


def test_redirect_is_replaced_by_target(dbq):
    assert dbq.resolveRedirectsAndDisambiguation([R + "Obama"]) == [R + "Barack_Obama"]


def test_disambiguation_page_expands_to_candidates(dbq):
    assert dbq.resolveRedirectsAndDisambiguation([R + "Mercury"]) == [
        R + "Mercury_(planet)", R + "Mercury_(element)"]


def test_plain_entity_is_kept_and_duplicates_removed(dbq):
    urls = [R + "Berlin", R + "Obama", R + "Barack_Obama"]
    assert dbq.resolveRedirectsAndDisambiguation(urls) == [R + "Berlin", R + "Barack_Obama"]


def test_resolution_does_not_clobber_pending_results(dbq):
    dbq.getQueryResult().append("pending")
    dbq.resolveRedirectsAndDisambiguation([R + "Obama"])
    assert dbq.getQueryResult() == ["pending"]


def test_redirect_resolution_is_off_by_default():
    import DBpediaQueries as module
    assert module.RESOLVE_REDIRECTS is False


def test_dism_reads_boolean_field_of_ask_result(monkeypatch):
    db = DBpediaQueries()

    class FakeResult:
        def convert(self):
            return {"head": {}, "boolean": True}

    monkeypatch.setattr(db.sparql, "query", lambda: FakeResult(), raising=False)
    assert db.dism(R + "Mercury") is True
