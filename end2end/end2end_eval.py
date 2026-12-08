"""端對端結果的 Precision / Recall / F1 計分（QALD 官方式答案集合精確比對）。

用法（在 repo root 執行）：

    python end2end/end2end_eval.py LCQUADendtoend.xlsx
    python end2end/end2end_eval.py QALDend2end.xlsx --sheet Glove-QALD8 --pred-col "system answer"
    python end2end/end2end_eval.py LCQUADendtoend.xlsx --legacy   # 舊版寬鬆比對，只供對照

計分規則（與 QALD 官方評估、前人論文 4.2 節的公式一致）：

* 標準答案與系統答案都先做正規化（URI 前綴展開、字面值去掉 datatype、
  數字與布林值統一格式），然後當成「集合」比較，一個答案只會被算一次。
* Precision(Q) = |正確的系統答案| / |系統答案|，
  Recall(Q) = |正確的系統答案| / |標準答案|，F1 為兩者的調和平均。
  因為是集合交集，Precision 與 Recall 都不會超過 1。
* 標準答案與系統答案都為空時記 P = R = F1 = 1；只有一邊為空時記 0。
* 標準答案為 ``Unapplicable``（DBpedia 已查不到答案）的題目不列入平均，
  另外回報略過的題數。可用 ``--keep-unapplicable`` 改為記 0 分。
* 總分為所有計分題目的 macro 平均。

舊版的子字串與模糊比對（``difflib`` ratio > 0.9）會讓錯誤答案得分、
Precision 也可能大於 1，因此只保留在 ``--legacy`` 供對照論文舊數字。
"""

import argparse
import ast
import difflib
import math
import re

import pandas as pd

UNAPPLICABLE = "Unapplicable"
SYSTEM_SEPARATOR = "◎"

PREFIXES = {
    "dbr:": "http://dbpedia.org/resource/",
    "res:": "http://dbpedia.org/resource/",
    "dbo:": "http://dbpedia.org/ontology/",
    "dbp:": "http://dbpedia.org/property/",
    "dbc:": "http://dbpedia.org/resource/Category:",
    "rdf:": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs:": "http://www.w3.org/2000/01/rdf-schema#",
    "owl:": "http://www.w3.org/2002/07/owl#",
    "xsd:": "http://www.w3.org/2001/XMLSchema#",
}

_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")


def _is_missing(value):
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and value.strip() in {"", "nan", "None"}


def normalize_answer(value):
    """把單一答案轉成可以精確比較的字串。"""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _normalize_number(value)

    text = str(value).strip().strip("'\"").strip()
    if not text:
        return ""

    if text.startswith("<") and text.endswith(">"):
        text = text[1:-1]

    # 字面值的 datatype："3"^^xsd:integer、3^^http://...#integer、3http://...XMLSchema#integer
    if "^^" in text:
        text = text.split("^^")[0].strip().strip("'\"")
    elif "XMLSchema#" in text and not text.startswith("http"):
        text = text.split("http")[0].strip().strip("'\"")

    lowered = text.lower()
    if lowered in {"true", "false"}:
        return lowered

    for prefix, namespace in PREFIXES.items():
        if text.startswith(prefix):
            text = namespace + text[len(prefix):]
            break

    if text.startswith("https://dbpedia.org/"):
        text = "http://" + text[len("https://"):]

    if _NUMBER.match(text):
        return _normalize_number(float(text))

    return text


def _normalize_number(number):
    number = float(number)
    if number.is_integer():
        return str(int(number))
    return repr(number)


def parse_answer_cell(value):
    """把 Excel 儲存格解析成答案清單；``Unapplicable`` 回傳 None。"""
    if _is_missing(value):
        return []
    if isinstance(value, (bool, int, float)):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return list(value)

    text = str(value).strip()
    if text == UNAPPLICABLE:
        return None

    if SYSTEM_SEPARATOR in text:
        return [part for part in text.split(SYSTEM_SEPARATOR) if part.strip()]

    if text.startswith("["):
        # 有些儲存格在 list 後面還接了說明文字，只取第一個 ']' 之前。
        literal = text[: text.find("]") + 1] if "]" in text else text + "]"
        try:
            parsed = ast.literal_eval(literal)
            if isinstance(parsed, (list, tuple)):
                return list(parsed)
        except (ValueError, SyntaxError):
            pass
        inner = literal.strip("[]")
        return [part for part in re.split(r"',\s*'|\",\s*\"", inner) if part.strip()]

    if text.endswith("@") or "@http" in text:
        return [part for part in text.split("@") if part.strip()]

    return [text]


def answer_set(answers):
    return {normalized for normalized in (normalize_answer(a) for a in answers) if normalized}


def score_question(gold, system):
    """回傳 (precision, recall, f1, 正確答案數)。gold 與 system 為答案清單。"""
    gold_set = answer_set(gold)
    system_set = answer_set(system)

    if not gold_set and not system_set:
        return 1.0, 1.0, 1.0, 0
    if not gold_set or not system_set:
        return 0.0, 0.0, 0.0, 0

    correct = len(gold_set & system_set)
    precision = correct / len(system_set)
    recall = correct / len(gold_set)
    f1 = 0.0 if correct == 0 else 2 * precision * recall / (precision + recall)
    return precision, recall, f1, correct


def legacy_score_question(gold, system):
    """舊版 end2end_eval.py 的寬鬆比對，只供和論文舊數字對照。

    會用子字串與 difflib 模糊比對，而且沒有一對一配對，所以 precision 可能大於 1。
    """
    ans = [str(a) for a in gold]
    pre = [str(p) for p in system]
    if not ans or not pre:
        return 0.0, 0.0, 0.0, 0

    correct = 0
    for a in ans:
        if a in pre:
            correct += 1
            continue
        if "http" in a:
            a = a.split("http")[0] if "XMLSchema#" in a else a.split("/")[-1]
        for p in pre:
            if a in p:
                correct += 1
                break
            if "http" in p:
                p = p.split("http")[0] if "XMLSchema#" in p else p.split("/")[-1]
            ratio = difflib.SequenceMatcher(lambda x: x in " _,", a.lower(), p.lower()).ratio()
            if ratio > 0.9:
                correct += 1
                break

    if correct == 0:
        return 0.0, 0.0, 0.0, 0
    precision = correct / len(pre)
    recall = correct / len(ans)
    return precision, recall, 2 * precision * recall / (precision + recall), correct


class EndToEnd_Evaluator:
    def __init__(self, end2end, gold_col="true answer", pred_col="system after Q type",
                 skip_unapplicable=True, legacy=False):
        self.ref_ans = list(end2end[gold_col])
        self.pre_ans = list(end2end[pred_col])
        self.skip_unapplicable = skip_unapplicable
        self.scorer = legacy_score_question if legacy else score_question

        self.precision = []
        self.recall = []
        self.f1 = []
        self.performace = []
        self.skipped = 0

    def evaluation(self):
        for gold_cell, system_cell in zip(self.ref_ans, self.pre_ans):
            gold = parse_answer_cell(gold_cell)
            if gold is None:
                if self.skip_unapplicable:
                    self.skipped += 1
                    self.performace.append([None, None, None])
                    continue
                gold = []
            system = parse_answer_cell(system_cell) or []

            precision, recall, f1, _ = self.scorer(gold, system)
            self.precision.append(precision)
            self.recall.append(recall)
            self.f1.append(f1)
            self.performace.append([precision, recall, f1])

        n = len(self.precision)
        result = {
            "Precision": sum(self.precision) / n if n else 0.0,
            "Recall": sum(self.recall) / n if n else 0.0,
            "F1-Measure": sum(self.f1) / n if n else 0.0,
            "Questions": n,
            "Skipped": self.skipped,
        }
        return result

    def per_question(self):
        return pd.DataFrame(self.performace, columns=["precision", "recall", "f1"])


def main(argv=None):
    parser = argparse.ArgumentParser(description="QALD 式端對端 Precision / Recall / F1 計分")
    parser.add_argument("path", nargs="?", default="LCQUADendtoend.xlsx", help="端對端結果 xlsx")
    parser.add_argument("--sheet", default=0, help="工作表名稱（預設第一張）")
    parser.add_argument("--gold-col", default="true answer")
    parser.add_argument("--pred-col", default="system after Q type")
    parser.add_argument("--keep-unapplicable", action="store_true",
                        help="把 Unapplicable 題目當成標準答案為空，而不是略過")
    parser.add_argument("--legacy", action="store_true", help="使用舊版寬鬆比對（只供對照）")
    parser.add_argument("--out", help="把每題分數寫到這個 xlsx")
    args = parser.parse_args(argv)

    end2end = pd.read_excel(args.path, sheet_name=args.sheet)
    evaluator = EndToEnd_Evaluator(
        end2end,
        gold_col=args.gold_col,
        pred_col=args.pred_col,
        skip_unapplicable=not args.keep_unapplicable,
        legacy=args.legacy,
    )
    result = evaluator.evaluation()
    if args.out:
        evaluator.per_question().to_excel(args.out)
    print(result)
    return result


if __name__ == "__main__":
    main()
