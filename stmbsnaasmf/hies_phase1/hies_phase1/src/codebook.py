"""Variable / value labels via pd.io.stata.StataReader (+ documented overrides) and the extended-missing probe."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pandas as pd
from pandas.io.stata import StataMissingValue

from .config import LabelOverride


def _as_code(x):
    try:
        f = float(x)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return x


def extract_codebook(path: Path, key: str, raw_dtypes: dict, overrides: list[LabelOverride],
                     rename_map: dict | None = None, derived: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Returns (variables_df, values_df, notes). Overrides change the *effective* label only; the raw label
    is always kept alongside, and the numeric data are never touched."""
    notes: dict = {"value_labels_ok": True, "label_set_mapping": "stata"}
    rename_map = rename_map or {}
    with pd.io.stata.StataReader(str(path), convert_categoricals=False) as rd:
        var_labels = rd.variable_labels()
        try:
            value_labels = rd.value_labels()
        except Exception as exc:  # odd label bytes in some files: keep going without value labels
            value_labels, notes["value_labels_ok"] = {}, False
            notes["value_labels_error"] = f"{type(exc).__name__}: {exc}"
        varlist = list(getattr(rd, "_varlist", None) or var_labels.keys())
        lbllist = getattr(rd, "_lbllist", None)
        typlist = getattr(rd, "_typlist", None)
        data_label = getattr(rd, "data_label", "")

    if lbllist is None or len(lbllist) != len(varlist):
        notes["label_set_mapping"] = "assumed label-set name == variable name (pandas internals unavailable)"
        lbllist = [v if v in value_labels else "" for v in varlist]

    var_rows, val_rows = [], []
    for i, v in enumerate(varlist):
        t = typlist[i] if typlist is not None and i < len(typlist) else None
        var_rows.append({
            "file": key, "column": v, "clean_column": rename_map.get(v, v),
            "stata_type": str(t) if t is not None else "", "pandas_dtype_raw": raw_dtypes.get(v, ""),
            "variable_label": var_labels.get(v, ""), "label_set": lbllist[i] or "", "source": "stata",
        })
        ls = lbllist[i]
        if ls and ls in value_labels:
            for code, text in value_labels[ls].items():
                val_rows.append({"file": key, "column": v, "label_set": ls, "code": _as_code(code),
                                 "label_raw": text, "label_effective": text, "label_source": "stata", "note": ""})

    vals = pd.DataFrame(val_rows, columns=["file", "column", "label_set", "code", "label_raw", "label_effective", "label_source", "note"])
    notes["overrides_applied"] = []
    for ov in overrides:
        for col in ov.columns:
            if col not in varlist:
                notes["overrides_applied"].append(f"{col}: column not in file; override skipped")
                continue
            for code, text in ov.labels.items():
                m = (vals["file"] == key) & (vals["column"] == col) & (vals["code"] == code)
                if m.any():
                    raw = vals.loc[m, "label_raw"].iloc[0]
                    vals.loc[m, "label_effective"] = text
                    vals.loc[m, "label_source"] = "override"
                    vals.loc[m, "note"] = ov.source if raw != text else f"override (same as raw). {ov.source}"
                else:
                    vals = pd.concat([vals, pd.DataFrame([{
                        "file": key, "column": col, "label_set": "(none: added by override)", "code": code,
                        "label_raw": pd.NA, "label_effective": text, "label_source": "override_added", "note": ov.source}])],
                        ignore_index=True)
            notes["overrides_applied"].append(f"{col}: {sorted(ov.labels)}")
    variables = pd.DataFrame(var_rows)
    for col, desc in (derived or {}).items():
        variables.loc[len(variables)] = {"file": key, "column": col, "clean_column": col, "stata_type": "", "pandas_dtype_raw": "",
                                         "variable_label": desc, "label_set": "", "source": "derived_by_pipeline"}
    notes["data_label"] = data_label
    return variables, vals, notes


def probe_extended_missings(path: Path, max_rows: int | None) -> dict:
    """Probe for Stata extended missings (.a-.z). pandas turns every missing into NaN on a normal read, so
    this re-reads (up to max_rows rows) with convert_missing=True and counts the StataMissingValue objects."""
    try:
        with pd.io.stata.StataReader(str(path), convert_categoricals=False, convert_missing=True) as rd:
            df = rd.read(nrows=max_rows) if max_rows else rd.read()
    except Exception as exc:
        return {"status": "probe_failed", "error": f"{type(exc).__name__}: {exc}"}
    found: dict[str, dict] = {}
    for col in df.columns:
        if df[col].dtype == object:
            c = Counter(v.string for v in df[col] if isinstance(v, StataMissingValue))
            ext = {k: n for k, n in c.items() if k != "."}
            if ext:
                found[col] = ext
    return {"status": "extended_missings_found" if found else "none_found", "rows_probed": int(len(df)),
            "complete": max_rows is None or len(df) < max_rows, "columns": found}


# "refus(ed|al)" on purpose: plain "refus" would also match item names like "refuse/waste collection"
_DK_PATTERN = re.compile(r"don.?t\s*know|\bd\.?\s?k\.?\b|\brefus(?:ed|al)\b", re.IGNORECASE)


def find_dk_label_candidates(values: pd.DataFrame, sentinel_pairs: set, structural_pairs: set,
                             decisions: dict | None = None) -> pd.DataFrame:
    """Columns whose Stata value labels name a 'don't know' / 'refused' code. REPORT ONLY: it never changes data.
    A DK code can be a missing-value marker (FIES) or a substantive answer category (e.g. water Q4 'Don't know = 3'),
    so a human decides, per (file, column, code), whether to add a rule to config/sentinels.yaml."""
    cols = ["file", "column", "code", "label_raw", "label_effective", "label_source", "configured_as"]
    if values.empty:
        return pd.DataFrame(columns=cols)
    hit = values["label_raw"].astype("string").str.contains(_DK_PATTERN, na=False) | \
        values["label_effective"].astype("string").str.contains(_DK_PATTERN, na=False)
    out = values.loc[hit, ["file", "column", "code", "label_raw", "label_effective", "label_source"]].copy()
    def cfgd(r):
        k = (r["file"], r["column"], r["code"])
        if k in sentinel_pairs:
            return "sentinel_rule"
        if k in structural_pairs:
            return "structural_code"
        if decisions and k in decisions:
            return f"decided: {decisions[k]}"
        return "NOT configured (review)"
    out["configured_as"] = out.apply(cfgd, axis=1) if len(out) else pd.Series(dtype="string")
    return out.sort_values(["file", "column", "code"]).reset_index(drop=True)
