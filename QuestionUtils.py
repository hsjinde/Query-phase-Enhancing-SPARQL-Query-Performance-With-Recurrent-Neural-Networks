"""問句前處理的小工具（純函式，不需要模型或網路）。"""

TRAILING_PUNCTUATION = "?.!。？！"


def strip_trailing_punctuation(question):
    """去掉問句結尾的空白與標點；結尾不是標點時保持原樣。

    >>> strip_trailing_punctuation("Who is the wife of Barack Obama?")
    'Who is the wife of Barack Obama'
    >>> strip_trailing_punctuation("Who is the wife of Barack Obama")
    'Who is the wife of Barack Obama'
    """
    return question.rstrip().rstrip(TRAILING_PUNCTUATION).rstrip()
