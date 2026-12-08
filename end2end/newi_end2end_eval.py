"""舊的 newi 版評估入口，改為呼叫 end2end_eval.py 的 QALD 式精確比對。

和 end2end_eval.py 的差別只剩預設讀 ``system answer`` 欄（答案型態過濾前的系統答案）。
兩支程式現在都會略過 ``Unapplicable`` 題目並回報略過題數，計分規則相同。

    python end2end/newi_end2end_eval.py LCQUADendtoend_2022.11.2.xlsx
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from end2end_eval import EndToEnd_Evaluator, main  # noqa: E402,F401


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--pred-col" not in args:
        args += ["--pred-col", "system answer"]
    if not args or args[0].startswith("--"):
        args = ["LCQUADendtoend_2022.11.2.xlsx"] + args
    main(args)
