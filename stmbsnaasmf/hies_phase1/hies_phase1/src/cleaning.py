"""Per-file cleaning steps. Each step is small, explicit, and returns a log dict for the QC report."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ItemFileConfig, SentinelRule, StructuralCodeRule

# --------------------------------------------------------------------------------------------
# 2. Strings
# --------------------------------------------------------------------------------------------


def clean_string_columns(df: pd.DataFrame) -> dict:
    """Strip whitespace; map '' and 'NULL' (case-insensitive) to pd.NA. Nothing is zero-filled.
    Returns {column: {n_stripped, n_blank_to_na, n_null_token_to_na}} for columns where something changed."""
    report: dict[str, dict] = {}
    for col in list(df.columns):
        s = df[col]
        if not (pd.api.types.is_object_dtype(s.dtype) or pd.api.types.is_string_dtype(s.dtype)):
            continue
        st = s.astype("string")
        stripped = st.str.strip()
        n_stripped = int((st.notna() & stripped.notna() & (stripped != st).fillna(False)).sum())
        blank = (stripped == "").fillna(False)
        nulltok = (stripped.str.upper() == "NULL").fillna(False)
        df[col] = stripped.mask(blank | nulltok, pd.NA).astype("string")
        if n_stripped or blank.any() or nulltok.any():
            report[col] = {
                "n_stripped": n_stripped,
                "n_blank_to_na": int(blank.sum()),
                "n_null_token_to_na": int(nulltok.sum()),
            }
    return report


# --------------------------------------------------------------------------------------------
# 3. quater / quarter
# --------------------------------------------------------------------------------------------


def normalize_quarter(df: pd.DataFrame, canonical: str = "quarter") -> dict:
    """Use a single spelling for the survey-quarter column. If both spellings occur in the same file they
    are compared: identical -> the misspelt one is dropped; different -> both kept and flagged."""
    other = "quater" if canonical == "quarter" else "quarter"
    has_c, has_o = canonical in df.columns, other in df.columns
    if has_o and not has_c:
        df.rename(columns={other: canonical}, inplace=True)
        return {"action": "renamed", "detail": f"{other} -> {canonical}"}
    if has_o and has_c:
        same = bool(((df[canonical] == df[other]) | (df[canonical].isna() & df[other].isna())).all())
        if same:
            df.drop(columns=[other], inplace=True)
            return {"action": "dropped_duplicate", "detail": f"both present and identical; dropped {other}"}
        return {"action": "conflict", "detail": f"both {canonical} and {other} present and DIFFERENT; both kept"}
    return {"action": "none", "detail": ""}


# --------------------------------------------------------------------------------------------
# 4. Islamabad
# --------------------------------------------------------------------------------------------


def add_islamabad_flag(df: pd.DataFrame) -> dict:
    """is_islamabad = first digit of INTEGER prcode == 6. Digits come from the Int64 -> string path
    (never via float, so no '....0'). Note: `province` codes Islamabad as 2 (Punjab)."""
    if "prcode" not in df.columns:
        return {"added": False, "reason": "no prcode column"}
    first = df["prcode"].astype("Int64").astype("string").str[0]
    flag = (first == "6").astype("boolean")
    flag = flag.mask(first.isna(), pd.NA)
    df["is_islamabad"] = flag
    info = {"added": True, "n_islamabad_rows": int(flag.fillna(False).sum())}
    if "province" in df.columns:
        prov = pd.to_numeric(df["province"], errors="coerce")
        isl = flag.fillna(False).astype(bool)
        info["n_islamabad_rows_province_eq_2"] = int((isl & (prov == 2)).sum())
        info["n_islamabad_rows_province_ne_2"] = int((isl & (prov != 2) & prov.notna()).sum())
    return info


# --------------------------------------------------------------------------------------------
# 7. Sentinels (scoped by file+column)
# --------------------------------------------------------------------------------------------


def apply_sentinels(df: pd.DataFrame, rules: list[SentinelRule], audit_columns: bool = True) -> list[dict]:
    """Replace documented sentinel codes by NA, ONLY in the (file, column) pairs listed in `rules`
    (the caller passes just this file's rules). One log record per (column, code), counts exact."""
    log: list[dict] = []
    for rule in rules:
        for col in rule.columns:
            base = {"file": rule.file, "column": col, "label": rule.label}
            if col not in df.columns:
                log.append({**base, "code": None, "n_replaced": 0, "status": "column_not_found"})
                continue
            s = df[col]
            if not pd.api.types.is_numeric_dtype(s.dtype):
                log.append({**base, "code": None, "n_replaced": 0, "status": "skipped_non_numeric"})
                continue
            mask = s.isin(list(rule.codes)).fillna(False).astype(bool)
            for code in rule.codes:
                n = int((s == code).fillna(False).sum())
                log.append({**base, "code": code, "n_replaced": n, "status": "ok"})
            if mask.any():
                all_int = all(float(c).is_integer() for c in rule.codes)
                if audit_columns:
                    aud = f"{col}__sentinel"
                    if aud not in df.columns:
                        orig = s.where(mask)
                        df[aud] = orig.astype("Int64") if all_int else orig
                new = s.mask(mask)
                if pd.api.types.is_integer_dtype(s.dtype):
                    new = new.astype("Int64")
                df[col] = new
    return log


def count_structural_codes(df: pd.DataFrame, rules: list[StructuralCodeRule]) -> list[dict]:
    """Documented structural codes (e.g. 98 = not alive in parent ids). Counted, never replaced."""
    out = []
    for rule in rules:
        for col in rule.columns:
            if col not in df.columns:
                out.append({"column": col, "code": None, "meaning": "", "n_rows": 0, "status": "column_not_found"})
                continue
            for code, meaning in rule.codes.items():
                out.append({"column": col, "code": code, "meaning": meaning,
                            "n_rows": int((df[col] == code).fillna(False).sum()), "status": "ok"})
    return out


# --------------------------------------------------------------------------------------------
# 8. Item files: total / header exclusion + flags
# --------------------------------------------------------------------------------------------


def resolve_item_column(df: pd.DataFrame, candidates: tuple[str, ...] | list[str]) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    return None


def _multiple_mask(codes: np.ndarray, n: int) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return np.isfinite(codes) & (codes > 0) & (np.mod(codes, n) == 0)


def exclude_item_totals(df: pd.DataFrame, cfg: ItemFileConfig, item_col: str) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Split into (kept, excluded, info). Excluded = documented total codes + documented header rule.
    Undocumented 'round' codes are only FLAGGED in info['audit'] (status 'flagged_candidate'), never dropped."""
    codes = pd.to_numeric(df[item_col], errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
    documented = np.isin(codes, np.array(cfg.total_codes, dtype="float64")) if cfg.total_codes else np.zeros(len(df), bool)
    qheader = np.isin(codes, np.array(cfg.header_codes, dtype="float64")) if cfg.header_codes else np.zeros(len(df), bool)
    qheader &= ~documented
    header = np.zeros(len(df), bool)
    for n in cfg.header_multiples:
        header |= _multiple_mask(codes, n)
    header &= ~documented & ~qheader
    excluded = documented | qheader | header
    flagged = np.zeros(len(df), bool)
    for n in cfg.flag_multiples:
        flagged |= _multiple_mask(codes, n)
    flagged &= ~excluded

    reason = np.where(documented, "documented_total", np.where(qheader, "questionnaire_header", np.where(
        header, "header_rule", np.where(flagged, "flagged_candidate", "regular"))))
    audit_src = pd.DataFrame({"code": codes, "status": reason})
    if "hhcode" in df.columns:
        audit_src["hhcode"] = df["hhcode"].to_numpy()
    g = audit_src.groupby(["code", "status"], dropna=False)
    audit = g.size().rename("n_rows").reset_index()
    if "hhcode" in audit_src.columns:
        audit["n_households"] = g["hhcode"].nunique().to_numpy()
    audit = audit.sort_values("code").reset_index(drop=True)
    kinds = {n.code: n.kind for n in cfg.non_amount_codes}
    audit["non_amount_kind"] = audit["code"].map(lambda c: kinds.get(int(c)) if pd.notna(c) else None)

    info = {
        "item_column": item_col,
        "n_non_numeric_item_codes": int((np.isnan(codes) & df[item_col].notna().to_numpy()).sum()),
        "n_excluded": int(excluded.sum()),
        "excluded_documented": sorted({int(c) for c in codes[documented]}),
        "excluded_questionnaire_headers": sorted({int(c) for c in codes[qheader]}),
        "excluded_by_header_rule": sorted({int(c) for c in codes[header]}),
        "flagged_candidates": sorted({int(c) for c in codes[flagged]}),
        "audit": audit,
    }
    return df.loc[~excluded].copy(), df.loc[excluded].copy(), info


# --------------------------------------------------------------------------------------------
# 8b. Item files: rows whose value cell is NOT a rupee amount (documented in the questionnaire)
# --------------------------------------------------------------------------------------------


def profile_non_amount_codes(df: pd.DataFrame, cfg: ItemFileConfig, item_col: str) -> list[dict]:
    """Count rows for codes that hold yes/no flags, district/country/relationship codes, percentages...
    When the questionnaire fixes the allowed values AND the value column is known, count values outside them.
    Report only: nothing is changed, and these rows are never reclassified as amounts or missing."""
    out = []
    codes = pd.to_numeric(df[item_col], errors="coerce")
    vcol = cfg.value_column if cfg.value_column in df.columns else None
    for na in cfg.non_amount_codes:
        m = codes == na.code
        rec = {"code": na.code, "kind": na.kind, "n_rows": int(m.sum()), "n_outside_allowed": None, "outside_examples": []}
        if na.allowed and vcol is not None and m.any():
            vals = pd.to_numeric(df.loc[m, vcol], errors="coerce")
            bad = vals.notna() & ~vals.isin(list(na.allowed))
            rec["n_outside_allowed"] = int(bad.sum())
            rec["outside_examples"] = sorted({float(v) for v in vals[bad].head(200)})[:5]
        out.append(rec)
    return out


# --------------------------------------------------------------------------------------------
# 12. Consistency checks (QC only, never a correction)
# --------------------------------------------------------------------------------------------


def run_product_checks(df: pd.DataFrame, checks: list) -> list[dict]:
    """a * b == c within a tolerance on rows where all three are non-null."""
    out = []
    for ck in checks:
        missing = [c for c in (ck.a, ck.b, ck.c) if c not in df.columns]
        if missing:
            out.append({"check": f"{ck.a}*{ck.b}={ck.c}", "status": "column_not_found", "missing": missing})
            continue
        a, b, c = (pd.to_numeric(df[x], errors="coerce") for x in (ck.a, ck.b, ck.c))
        ok_rows = a.notna() & b.notna() & c.notna()
        n = int(ok_rows.sum())
        bad = int((ok_rows & ((a * b - c).abs() > ck.tolerance)).sum())
        out.append({"check": f"{ck.a}*{ck.b}={ck.c}", "status": "ok", "n_rows_checked": n, "n_mismatch": bad,
                    "share": (bad / n) if n else 0.0, "warn_share": ck.warn_share, "source": ck.source})
    return out
