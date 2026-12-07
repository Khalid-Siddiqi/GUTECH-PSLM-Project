"""ID handling: integer casting, hhcode validation / derivation. Person identity is ("hhcode", "idc")."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .errors import PipelineAssertionError

HH_MULTIPLIER = 1000
PERSON_KEY = ("hhcode", "idc")


def to_int64_checked(series: pd.Series, name: str = "") -> pd.Series:
    """Cast a numeric / numeric-string column to nullable Int64.

    Raises PipelineAssertionError when a non-null value is not integer-valued (nothing is rounded
    silently) or not numeric. float64 represents integers exactly up to 2**53, far above hhcode (~1e11).
    """
    label = name or series.name
    if pd.api.types.is_bool_dtype(series.dtype):
        raise PipelineAssertionError(f"column {label!r} is boolean, expected an integer-valued id")
    if pd.api.types.is_integer_dtype(series.dtype):
        return series.astype("Int64")
    num = series
    if not pd.api.types.is_numeric_dtype(series.dtype):
        num = pd.to_numeric(series, errors="coerce")
        bad = num.isna() & series.notna()
        if bad.any():
            ex = series[bad].iloc[0]
            raise PipelineAssertionError(f"column {label!r}: {int(bad.sum())} non-numeric values, e.g. {ex!r}")
    arr = pd.Series(num).to_numpy(dtype="float64", na_value=np.nan)
    finite = np.isfinite(arr)
    nonnull = ~np.isnan(arr)
    if (nonnull & ~finite).any():
        raise PipelineAssertionError(f"column {label!r} contains +/-inf")
    frac = np.zeros(arr.shape, dtype=bool)
    frac[finite] = arr[finite] != np.round(arr[finite])
    if frac.any():
        ex = arr[frac][0]
        raise PipelineAssertionError(
            f"column {label!r}: {int(frac.sum())} non-integer values (e.g. {ex}); refusing to round an id"
        )
    out = np.where(finite, np.round(arr), 0).astype("int64")
    return pd.Series(pd.arrays.IntegerArray(out, mask=~finite), index=series.index, name=series.name)


def cast_id_columns(df: pd.DataFrame, primary: tuple[str, ...], secondary: tuple[str, ...]) -> dict:
    """Cast ID columns in place. Primary ids must be integer-valued (error otherwise); secondary
    structural keys are cast when possible and otherwise left raw with a note.
    Returns {column: {"raw_dtype": ..., "clean_dtype": ..., "note": ...}}."""
    notes: dict[str, dict] = {}
    for col in primary:
        if col in df.columns:
            raw = str(df[col].dtype)
            df[col] = to_int64_checked(df[col], col)
            notes[col] = {"raw_dtype": raw, "clean_dtype": str(df[col].dtype), "note": ""}
    for col in secondary:
        if col in df.columns and col not in notes:
            raw = str(df[col].dtype)
            try:
                df[col] = to_int64_checked(df[col], col)
                notes[col] = {"raw_dtype": raw, "clean_dtype": "Int64", "note": ""}
            except PipelineAssertionError as exc:
                notes[col] = {"raw_dtype": raw, "clean_dtype": raw, "note": f"left raw: {exc}"}
    return notes


def derive_or_validate_hhcode(df: pd.DataFrame, raw_hhcode_dtype: str = "") -> tuple[pd.DataFrame, dict]:
    """Enforce hhcode = prcode * 1000 + hhno.

    * hhno must be in [0, 1000) so the multiplication cannot collide (assertion, always).
    * Files that already have hhcode + prcode + hhno: the formula is ASSERTED on every row where all
      three are non-null, BEFORE any backfill. Mismatch -> PipelineAssertionError.
    * Missing hhcode column (or null cells) is backfilled from the formula (int64 semantics).
    * If prcode or hhno is absent the formula cannot be used; hhcode is left as is (or absent).

    Returns (df, info) with info['status'] in
    {'validated', 'validated_and_backfilled', 'derived', 'present_unvalidated', 'not_derivable'}.
    """
    info: dict = {"status": "not_derivable", "n_backfilled": 0, "n_checked": 0, "note": ""}
    have = {c: c in df.columns for c in ("hhcode", "prcode", "hhno")}

    if have["hhcode"]:
        df["hhcode"] = to_int64_checked(df["hhcode"], "hhcode")

    if not (have["prcode"] and have["hhno"]):
        if have["hhcode"]:
            info["status"] = "present_unvalidated"
            info["note"] = "prcode and/or hhno missing: formula cannot be checked"
        else:
            info["note"] = "no hhcode and no prcode+hhno: file has no household key"
        return df, info

    prcode = to_int64_checked(df["prcode"], "prcode")
    hhno = to_int64_checked(df["hhno"], "hhno")
    nn = hhno.dropna()
    if len(nn) and ((nn < 0).any() or (nn >= HH_MULTIPLIER).any()):
        bad = nn[(nn < 0) | (nn >= HH_MULTIPLIER)]
        raise PipelineAssertionError(
            f"hhno outside [0, {HH_MULTIPLIER}) in {len(bad)} rows (e.g. {int(bad.iloc[0])}): "
            f"prcode*{HH_MULTIPLIER}+hhno would collide"
        )
    derived = prcode * HH_MULTIPLIER + hhno

    if have["hhcode"]:
        hh = df["hhcode"]
        both = hh.notna() & derived.notna()
        info["n_checked"] = int(both.sum())
        mism = both & (hh.fillna(0) != derived.fillna(0))
        if mism.any():
            i = mism.idxmax()
            dtype_hint = (
                " (hhcode is float32 in the raw file: precision loss?)" if "float32" in raw_hhcode_dtype else ""
            )
            raise PipelineAssertionError(
                f"hhcode != prcode*{HH_MULTIPLIER}+hhno in {int(mism.sum())} of {info['n_checked']} rows; "
                f"first at index {i}: hhcode={int(hh[i])}, prcode={int(prcode[i])}, hhno={int(hhno[i])}{dtype_hint}"
            )
        fill = hh.isna() & derived.notna()
        info["n_backfilled"] = int(fill.sum())
        df["hhcode"] = hh.where(~fill, derived)
        info["status"] = "validated_and_backfilled" if fill.any() else "validated"
    else:
        df.insert(0, "hhcode", derived)
        info["status"] = "derived"
        info["n_backfilled"] = int(derived.notna().sum())
    return df, info


def check_unique(df: pd.DataFrame, key: list[str] | tuple[str, ...]) -> dict:
    """Uniqueness at a declared grain. Reports, never fixes."""
    missing = [c for c in key if c not in df.columns]
    if missing:
        return {"checked": False, "reason": f"key column(s) not in file: {missing}", "key": list(key)}
    sub = df[list(key)]
    n_null = int(sub.isna().any(axis=1).sum())
    dup = sub.duplicated(keep=False)
    n_dup_rows = int(dup.sum())
    example = None
    if n_dup_rows:
        example = {k: (None if pd.isna(v) else int(v) if isinstance(v, (int, np.integer)) else v)
                   for k, v in sub[dup].iloc[0].items()}
    return {
        "checked": True,
        "key": list(key),
        "n_rows": int(len(df)),
        "n_null_key_rows": n_null,
        "n_rows_in_duplicate_groups": n_dup_rows,
        "n_duplicate_keys": int(sub[sub.duplicated(keep="first")].drop_duplicates().shape[0]) if n_dup_rows else 0,
        "example": example,
        "unique": n_dup_rows == 0 and n_null == 0,
    }
