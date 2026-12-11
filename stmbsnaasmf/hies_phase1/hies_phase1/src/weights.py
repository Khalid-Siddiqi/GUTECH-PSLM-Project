"""Weight file handling. Weights live at PSU grain (prcode); data files attach them many-to-one."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .errors import PipelineAssertionError
from .keys import to_int64_checked


def load_weights(df: pd.DataFrame, weight_col: str = "weight") -> pd.DataFrame:
    """Validate and return the PSU-level weight table [prcode (Int64), weight_psu (float64)]."""
    for c in ("prcode", weight_col):
        if c not in df.columns:
            raise PipelineAssertionError(f"weight file lacks required column {c!r}")
    prcode = to_int64_checked(df["prcode"], "prcode")
    if prcode.isna().any():
        raise PipelineAssertionError(f"weight file has {int(prcode.isna().sum())} null prcode values")
    dup = prcode.duplicated(keep=False)
    if dup.any():
        raise PipelineAssertionError(
            f"prcode is not unique in the weight file: {int(prcode[dup].nunique())} prcodes repeated "
            f"(e.g. {int(prcode[dup].iloc[0])}); a many-to-one merge is impossible"
        )
    w = pd.to_numeric(df[weight_col], errors="coerce").astype("float64")
    return pd.DataFrame({"prcode": prcode, "weight_psu": w})


def merge_weights(df: pd.DataFrame, weights: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Left-merge weight_psu onto df by prcode with validate='m:1' (row count and order preserved).
    Returns (merged, info); info lists unmatched prcodes and the match rate (by rows)."""
    if "prcode" not in df.columns:
        return df, {"merged": False, "reason": "file has no prcode column"}
    n_before = len(df)
    merged = df.merge(weights, on="prcode", how="left", validate="m:1")
    assert len(merged) == n_before, "many-to-one merge changed the row count"
    matched = merged["weight_psu"].notna()
    unmatched = pd.Series(merged.loc[~matched, "prcode"].dropna().unique()).sort_values()
    missing_from_file = np.setdiff1d(weights["prcode"].to_numpy(dtype="int64"),
                                     df["prcode"].dropna().to_numpy(dtype="int64"))
    info = {
        "merged": True,
        "n_rows": n_before,
        "n_rows_matched": int(matched.sum()),
        "match_rate_rows": float(matched.mean()) if n_before else float("nan"),
        "n_unmatched_prcodes": int(len(unmatched)),
        "unmatched_prcodes_sample": [int(x) for x in unmatched.head(20)],
        "n_weight_prcodes_absent_from_file": int(len(missing_from_file)),
    }
    return merged, info


def weighted_totals_at_grain(merged: pd.DataFrame, grain: str) -> dict:
    """Weight sums with the grain stated explicitly.
    household/person grain: sum of weight_psu over rows (= households / persons represented).
    item grain: NEVER summed over item rows; only over DISTINCT households."""
    out: dict = {}
    if "weight_psu" not in merged.columns:
        return out
    if "hhcode" in merged.columns:
        hh = merged.drop_duplicates("hhcode")
        out["weighted_households_distinct_hhcode"] = float(hh["weight_psu"].sum())
        out["n_distinct_households"] = int(len(hh))
    if grain == "person":
        out["weighted_persons_rows"] = float(merged["weight_psu"].sum())
    elif grain in ("item", "business_item"):
        out["note"] = "item-grain rows are NOT summed; only distinct households are weighted"
    return out
