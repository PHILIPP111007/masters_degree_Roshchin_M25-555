"""Kaggle custom metric: SQuAD-style token F1."""
import re
from collections import Counter

import pandas as pd


class ParticipantVisibleError(Exception):
    pass


def _norm(s: str) -> str:
    s = str(s).lower().replace("ё", "е")
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def _tokens(s: str) -> list[str]:
    n = _norm(s)
    return n.split() if n else []


def _f1(pred: str, gold: str) -> float:
    p, g = _tokens(pred), _tokens(gold)
    if not p and not g:
        return 1.0
    if not p or not g:
        return 0.0
    common = sum((Counter(p) & Counter(g)).values())
    if not common:
        return 0.0
    prec = common / len(p)
    rec = common / len(g)
    return 2 * prec * rec / (prec + rec)


def _golds(val) -> list[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        raise ParticipantVisibleError("empty answer")
    if isinstance(val, list):
        xs = [str(x) for x in val]
    else:
        s = str(val).strip()
        if s.startswith("["):
            import json
            try:
                parsed = json.loads(s)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, list):
                xs = [str(x) for x in parsed]
            else:
                xs = [s]
        else:
            xs = [s]
    xs = [x for x in xs if str(x).strip()]
    if not xs:
        raise ParticipantVisibleError("empty answer")
    return xs


def score(
    solution: pd.DataFrame,
    submission: pd.DataFrame,
    row_id_column_name: str,
) -> float:
    """Mean token F1. Gold `answer` may be a string or a JSON list of aliases."""
    if row_id_column_name not in solution.columns:
        raise ParticipantVisibleError(f"solution missing {row_id_column_name}")
    if row_id_column_name not in submission.columns:
        raise ParticipantVisibleError(f"submission missing {row_id_column_name}")
    if "answer" not in submission.columns:
        raise ParticipantVisibleError("submission missing answer")
    if "answer" not in solution.columns:
        raise ParticipantVisibleError("solution missing answer")

    sol = solution.set_index(row_id_column_name)
    sub = submission.set_index(row_id_column_name)
    if sub.index.duplicated().any():
        raise ParticipantVisibleError("duplicate ids in submission")
    try:
        sub = sub.reindex(sol.index)
    except Exception:
        raise ParticipantVisibleError("could not align submission ids to solution")
    if sub["answer"].isna().any():
        raise ParticipantVisibleError("missing predictions for some ids")

    n = len(sol.index)
    if n == 0:
        return 0.0
    s = 0.0
    for idx in sol.index:
        pred = "" if sub.at[idx, "answer"] is None else str(sub.at[idx, "answer"])
        golds = _golds(sol.at[idx, "answer"])
        s += max(_f1(pred, g) for g in golds)
    return float(s) / float(n)
