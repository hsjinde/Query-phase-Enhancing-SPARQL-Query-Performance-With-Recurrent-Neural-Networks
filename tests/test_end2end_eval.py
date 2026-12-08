"""end2end/end2end_eval.py 的計分規則測試（QALD 式答案集合精確比對）。"""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "end2end"))

from end2end_eval import (  # noqa: E402
    EndToEnd_Evaluator,
    legacy_score_question,
    normalize_answer,
    parse_answer_cell,
    score_question,
)

R = "http://dbpedia.org/resource/"


# --- 審查報告中舊版會高估的三個案例 --------------------------------------------

def test_substring_match_no_longer_counts_and_precision_never_exceeds_one():
    gold = [R + "John", R + "John_Smith"]
    system = [R + "John_Smith_Jr"]

    assert legacy_score_question(gold, system)[0] == 2.0  # 舊版的錯誤
    assert score_question(gold, system)[:3] == (0.0, 0.0, 0.0)


def test_number_is_not_matched_inside_uri():
    assert score_question(["1"], [R + "Year_2021"])[:3] == (0.0, 0.0, 0.0)


def test_partial_name_is_not_matched():
    gold = [R + "Paris", R + "Lyon", R + "Nice"]
    assert score_question(gold, [R + "Paris_Hilton"])[:3] == (0.0, 0.0, 0.0)


# --- 一般計分 --------------------------------------------------------------------

def test_partial_overlap():
    gold = [R + "A", R + "B"]
    system = [R + "A", R + "C", R + "D", R + "E"]
    p, r, f1, correct = score_question(gold, system)
    assert correct == 1
    assert p == pytest.approx(0.25)
    assert r == pytest.approx(0.5)
    assert f1 == pytest.approx(1 / 3)


def test_duplicates_are_counted_once():
    p, r, f1, _ = score_question([R + "A"], [R + "A", "dbr:A", R + "A"])
    assert (p, r, f1) == (1.0, 1.0, 1.0)


def test_both_empty_scores_one_and_one_side_empty_scores_zero():
    assert score_question([], [])[:3] == (1.0, 1.0, 1.0)
    assert score_question([R + "A"], [])[:3] == (0.0, 0.0, 0.0)
    assert score_question([], [R + "A"])[:3] == (0.0, 0.0, 0.0)


# --- 正規化 ----------------------------------------------------------------------

@pytest.mark.parametrize("raw, expected", [
    ("dbr:Berlin", R + "Berlin"),
    ("<http://dbpedia.org/resource/Berlin>", R + "Berlin"),
    ("https://dbpedia.org/resource/Berlin", R + "Berlin"),
    ('"42"^^xsd:integer', "42"),
    ("42http://www.w3.org/2001/XMLSchema#integer", "42"),
    ("42.0", "42"),
    (42, "42"),
    (True, "true"),
    ("False", "false"),
    ("'1961-08-04'", "1961-08-04"),
])
def test_normalize_answer(raw, expected):
    assert normalize_answer(raw) == expected


def test_normalization_does_not_fold_case_of_uris():
    assert normalize_answer(R + "Paris") != normalize_answer(R + "paris")


# --- 儲存格解析 ------------------------------------------------------------------

def test_parse_list_literal_keeps_commas_inside_answers():
    cell = "['Washington, D.C.', 'http://dbpedia.org/resource/Paris']"
    assert parse_answer_cell(cell) == ["Washington, D.C.", R + "Paris"]


def test_parse_list_literal_with_trailing_text():
    assert parse_answer_cell("['a', 'b'] (2 answers)") == ["a", "b"]


def test_parse_system_separator_and_missing_values():
    assert parse_answer_cell(R + "A◎" + R + "B") == [R + "A", R + "B"]
    assert parse_answer_cell(float("nan")) == []
    assert parse_answer_cell("") == []
    assert parse_answer_cell("Unapplicable") is None


# --- 整體評估 --------------------------------------------------------------------

def _frame():
    return pd.DataFrame({
        "true answer": [
            "['http://dbpedia.org/resource/A']",
            "['http://dbpedia.org/resource/John', 'http://dbpedia.org/resource/John_Smith']",
            "Unapplicable",
            "[True]",
        ],
        "system after Q type": [
            R + "A",
            R + "John_Smith_Jr",
            R + "X",
            "True",
        ],
    })


def test_evaluator_skips_unapplicable_and_averages_over_scored_questions():
    result = EndToEnd_Evaluator(_frame()).evaluation()
    assert result["Questions"] == 3
    assert result["Skipped"] == 1
    assert result["Precision"] == pytest.approx(2 / 3)
    assert result["Recall"] == pytest.approx(2 / 3)
    assert result["F1-Measure"] == pytest.approx(2 / 3)


def test_evaluator_can_keep_unapplicable_as_empty_gold():
    result = EndToEnd_Evaluator(_frame(), skip_unapplicable=False).evaluation()
    assert result["Questions"] == 4
    assert result["Precision"] == pytest.approx(2 / 4)


def test_scores_are_bounded():
    evaluator = EndToEnd_Evaluator(_frame())
    evaluator.evaluation()
    assert all(0.0 <= p <= 1.0 for p in evaluator.precision)
    assert all(0.0 <= r <= 1.0 for r in evaluator.recall)
