"""HIES 2024-25 Phase 1 cleaning + QC pipeline.

    python -m src.clean_hies --data-dir "path/to/folder/with/dta/files"

Reads every .dta found under --data-dir (never modifies it), writes cleaned per-file outputs, a codebook
and a QC report under --out-dir. No research question, no analysis table, no imputation.
"""
from __future__ import annotations

import argparse
import logging
import sys
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import __version__
from .cleaning import (add_islamabad_flag, apply_sentinels, clean_string_columns, count_structural_codes,
                       exclude_item_totals, normalize_quarter, profile_non_amount_codes, resolve_item_column,
                       run_product_checks)
from .codebook import extract_codebook, find_dk_label_candidates, probe_extended_missings
from .config import Config, ItemFileConfig, file_key, load_config
from .errors import LFSPointerError, PipelineError
from .io_utils import (assign_output_names, detect_lfs_pointer, discover_dta_files, find_local_docs, read_dta,
                       sha256_file)
from .keys import cast_id_columns, check_unique, derive_or_validate_hhcode
from .qc import Check, FileQC, apply_reviewed_exceptions, write_reports
from .weights import load_weights, merge_weights, weighted_totals_at_grain

# ------------------------------------------------------------------------------------------------
# EDIT ME (or pass --data-dir): folder that contains the .dta files, searched recursively.
DATA_DIR = Path(".")
# ------------------------------------------------------------------------------------------------

log = logging.getLogger("hies")


@dataclass
class RunContext:
    config: Config
    out_dir: Path
    use_expectations: bool = False
    write_csv: bool = True
    attach_weights: bool = False
    probe_rows: int | None = 250_000
    weights: pd.DataFrame | None = None
    weight_note: str = "no weight file found"


@dataclass
class RunResult:
    files: list[FileQC] = field(default_factory=list)
    global_checks: list[Check] = field(default_factory=list)
    out_dir: Path = Path("outputs")


def _is_weight_file(key: str, cfg: Config) -> bool:
    return key in tuple(s.lower() for s in cfg.settings.weight_file_stems)


def _item_cfg(key: str, cfg: Config) -> tuple[ItemFileConfig | None, tuple[str, ...]]:
    ic = cfg.item_files.get(key)
    spec = cfg.file_specs.get(key)
    cols = ic.item_column if ic else (spec.item_column if spec and spec.item_column else ("itc", "code"))
    return ic, tuple(cols)


# ------------------------------------------------------------------------------------------------
def process_file(path: Path, out_name: str, root: Path, ctx: RunContext, art: dict) -> FileQC:
    """Clean + QC one .dta. `art` collects cross-file artifacts (codebook, sentinel logs, flagged items)."""
    cfg, st = ctx.config, ctx.config.settings
    key = file_key(path)
    spec = cfg.file_specs.get(key)
    try:
        rel = str(path.relative_to(root))
    except ValueError:
        rel = str(path)
    qc = FileQC(file=path.name, key=key, rel_path=rel, grain=spec.grain if spec else "unknown")
    sha_before = sha256_file(path)
    log.info("processing %s", path.name)
    try:
        # ---- 1. load (LFS guard) -------------------------------------------------------------
        df = read_dta(path)
        qc.add("lfs_pointer", "PASS", "real Stata file (not a Git LFS pointer)")
        qc.rows_raw, qc.n_columns_raw = len(df), df.shape[1]
        raw_dtypes = {c: str(t) for c, t in df.dtypes.items()}
        if ctx.use_expectations and spec and spec.rows is not None:
            ok = len(df) == spec.rows
            qc.add("row_count_vs_readme", "PASS" if ok else "WARN",
                   f"raw rows {len(df):,} vs README {spec.rows:,}" + ("" if ok else f" (diff {len(df) - spec.rows:+,})"))

        # ---- 2. strings ----------------------------------------------------------------------
        srep = clean_string_columns(df)
        if srep:
            tot = {k: sum(v[k] for v in srep.values()) for k in ("n_stripped", "n_blank_to_na", "n_null_token_to_na")}
            qc.add("string_cleaning", "INFO", f"{len(srep)} string columns changed: {tot['n_stripped']:,} stripped, "
                   f"{tot['n_blank_to_na']:,} blank->NA, {tot['n_null_token_to_na']:,} 'NULL'->NA (no zero-fill)")
        else:
            qc.add("string_cleaning", "INFO", "no string changes needed")

        # ---- 3. quarter ----------------------------------------------------------------------
        rename_map = {}
        qn = normalize_quarter(df, st.quarter_canonical)
        if qn["action"] != "none":
            qc.add("quarter_name", "WARN" if qn["action"] == "conflict" else "INFO", qn["detail"])
            if qn["action"] == "renamed":
                rename_map = {"quater": st.quarter_canonical, "quarter": st.quarter_canonical}

        # ---- 4. ids + hhcode -----------------------------------------------------------------
        dtype_notes = cast_id_columns(df, st.id_columns, st.secondary_integer_columns)
        qc.add("id_dtypes", "INFO", "; ".join(
            f"{c}: {n['raw_dtype']}->{n['clean_dtype']}" + (f" [{n['note']}]" if n["note"] else "") for c, n in dtype_notes.items())
            or "no id columns present")
        if "hhcode" in raw_dtypes and "float32" in raw_dtypes["hhcode"]:
            qc.add("hhcode_float32", "WARN", "hhcode is float32 in the raw file (11-digit ids are not exact in float32)")
        df, hh = derive_or_validate_hhcode(df, raw_hhcode_dtype=raw_dtypes.get("hhcode", ""))
        derived_cols: dict[str, str] = {}
        if hh["status"] in ("validated", "validated_and_backfilled"):
            qc.add("hhcode_formula", "PASS", f"hhcode == prcode*1000+hhno on all {hh['n_checked']:,} checked rows; "
                   f"hhno<1000 asserted; backfilled {hh['n_backfilled']:,} null hhcode cells")
        elif hh["status"] == "derived":
            qc.add("hhcode_formula", "PASS", f"hhcode absent in raw file; derived as prcode*1000+hhno (int64) for {hh['n_backfilled']:,} rows; hhno<1000 asserted")
            derived_cols["hhcode"] = "derived by pipeline: prcode*1000+hhno (int64)"
        else:
            qc.add("hhcode_formula", "INFO", hh["note"] or hh["status"])
        if "hhcode" in df.columns:
            qc.n_households = int(df["hhcode"].nunique())
            if ctx.use_expectations and spec and spec.households is not None:
                ok = qc.n_households == spec.households
                qc.add("household_count_vs_readme", "PASS" if ok else "WARN",
                       f"households {qc.n_households:,} vs README {spec.households:,}")
            else:
                qc.add("household_count", "INFO", f"{qc.n_households:,} distinct hhcode")

        # ---- 5. codebook + probe (from the untouched file on disk) ---------------------------
        vdf, valdf, cnotes = extract_codebook(path, key, raw_dtypes, cfg.overrides_for(key), rename_map)
        if not cnotes["value_labels_ok"]:
            qc.add("codebook", "WARN", f"value labels could not be read: {cnotes.get('value_labels_error')}")
        ov = cnotes["overrides_applied"]
        qc.add("codebook", "INFO", f"{len(vdf)} variables, {len(valdf)} value-label rows; label-set mapping: {cnotes['label_set_mapping']}"
               + (f"; overrides: {'; '.join(ov)}" if ov else ""))
        probe = probe_extended_missings(path, ctx.probe_rows)
        if probe["status"] == "extended_missings_found":
            qc.add("extended_missings", "WARN", f"Stata extended missings found (read as plain NaN, kind lost): {probe['columns']}")
        elif probe["status"] == "probe_failed":
            qc.add("extended_missings", "INFO", f"probe failed ({probe['error']}); not investigated further")
        else:
            qc.add("extended_missings", "INFO", f"none found in {probe['rows_probed']:,} rows probed" + ("" if probe["complete"] else " (first rows only)"))

        # ---- 6. Islamabad ---------------------------------------------------------------------
        if st.add_islamabad_flag:
            isl = add_islamabad_flag(df)
            if isl["added"]:
                derived_cols["is_islamabad"] = "derived by pipeline: first digit of integer prcode == 6"
                extra = ""
                if "n_islamabad_rows_province_eq_2" in isl:
                    extra = f"; province==2 on {isl['n_islamabad_rows_province_eq_2']:,} of them (expected: Punjab coding)"
                qc.add("islamabad_flag", "INFO", f"{isl['n_islamabad_rows']:,} Islamabad rows{extra}")

        # ---- 7. item-shaped files: totals ---------------------------------------------------
        excluded_df = None
        item_cfg, item_cands = _item_cfg(key, cfg)
        item_col = resolve_item_column(df, item_cands) if (spec and spec.grain in ("item", "business_item")) or item_cfg else None
        if item_cfg and item_col:
            df, excluded_df, iinfo = exclude_item_totals(df, item_cfg, item_col)
            audit = iinfo.pop("audit")
            audit.insert(0, "file", key)
            art["item_audits"][out_name] = audit
            qc.add("item_total_exclusion", "INFO",
                   f"item column `{item_col}`: excluded {iinfo['n_excluded']:,} rows (README totals {iinfo['excluded_documented']}; "
                   f"questionnaire header lines {iinfo['excluded_questionnaire_headers']}; '*000' rule {iinfo['excluded_by_header_rule']}); "
                   + ("excluded rows saved to a sidecar file" if iinfo["n_excluded"] else "nothing to exclude"))
            if iinfo["excluded_by_header_rule"]:
                qc.add("item_header_rule_review", "INFO", f"codes removed by the '*000' header rule (verify they are headers): {iinfo['excluded_by_header_rule']}")
            if iinfo["flagged_candidates"]:
                qc.add("item_flagged_candidates", "WARN",
                       f"UNDOCUMENTED header/total-looking codes kept in the data, please review: {iinfo['flagged_candidates']}")
                for _, r in audit[audit["status"] == "flagged_candidate"].iterrows():
                    art["flagged_items"].append({"file": key, "code": int(r["code"]), "n_rows": int(r["n_rows"]),
                                                 "n_households": int(r["n_households"]) if "n_households" in r else None, "status": "flagged_candidate"})
            for rec in profile_non_amount_codes(df, item_cfg, item_col):
                if rec["n_rows"] == 0:
                    continue
                msg = f"code {rec['code']} ({rec['kind']}): {rec['n_rows']:,} rows hold a non-rupee value; keep out of rupee sums"
                if rec["n_outside_allowed"] is not None:
                    msg += f"; value outside allowed set in {rec['n_outside_allowed']:,} rows" + (
                        f" (e.g. {rec['outside_examples']})" if rec["n_outside_allowed"] else "")
                qc.add("non_amount_code", "WARN" if rec["n_outside_allowed"] else "INFO", msg)
            if iinfo["n_non_numeric_item_codes"]:
                qc.add("item_codes_non_numeric", "WARN", f"{iinfo['n_non_numeric_item_codes']} non-numeric item codes ignored by the totals rules")
        elif item_cfg and not item_col:
            qc.add("item_total_exclusion", "WARN", f"item column not found among {list(item_cands)}; totals NOT excluded (left raw)")
        elif spec and spec.grain in ("item", "business_item"):
            qc.add("item_total_exclusion", "INFO", "no documented total rows for this file; nothing excluded")

        # ---- 8. sentinels (scoped) -----------------------------------------------------------
        slog = apply_sentinels(df, cfg.sentinels_for(key), audit_columns=st.sentinel_audit_columns)
        art["sentinel_log"].extend(slog)
        if slog:
            ok = [r for r in slog if r["status"] == "ok"]
            bad = [r for r in slog if r["status"] != "ok"]
            per_col: dict[str, int] = {}
            for r in ok:
                per_col[r["column"]] = per_col.get(r["column"], 0) + r["n_replaced"]
            qc.add("sentinel_replacements", "INFO", "replaced by NA (config columns only): " + ", ".join(f"{c}={n:,}" for c, n in per_col.items()))
            if bad:
                qc.add("sentinel_config_problems", "WARN", "; ".join(f"{r['column']}: {r['status']}" for r in bad))
            for r in ok:
                if r["n_replaced"] and st.sentinel_audit_columns:
                    derived_cols[f"{r['column']}__sentinel"] = "derived by pipeline: original sentinel code where the value was set to NA"
        else:
            qc.add("sentinel_replacements", "INFO", "no sentinel rules configured for this file (values left raw)")
        structural = count_structural_codes(df, cfg.structural_for(key))
        for r in structural:
            art["structural_log"].append({"file": key, **r})
        if structural:
            qc.add("structural_codes", "INFO", "kept raw (not DK): " + "; ".join(
                f"{r['column']}={r['code']} ({r['meaning']}): {r['n_rows']:,}" for r in structural if r["status"] == "ok"))

        # ---- 9. weights ----------------------------------------------------------------------
        weight_input = None
        if _is_weight_file(key, cfg):
            wtab = load_weights(df, st.weight_column)
            ctx.weights, ctx.weight_note = wtab, "ok"
            qc.add("weight_prcode_unique", "PASS", f"{len(wtab):,} PSU rows, prcode unique; weight min/median/max = "
                   f"{wtab['weight_psu'].min():.1f}/{wtab['weight_psu'].median():.1f}/{wtab['weight_psu'].max():.1f}; "
                   f"{int(wtab['weight_psu'].isna().sum())} null, {int((wtab['weight_psu'] <= 0).sum())} non-positive")
            if (wtab["weight_psu"].isna() | (wtab["weight_psu"] <= 0)).any():
                qc.add("weight_values", "WARN", "weight file has null or non-positive weights")
        elif ctx.weights is not None and "prcode" in df.columns:
            merged, minfo = merge_weights(df, ctx.weights)
            rate = minfo["match_rate_rows"]
            status = "PASS" if minfo["n_unmatched_prcodes"] == 0 else ("WARN" if rate >= 0.99 else "FAIL")
            qc.add("weight_merge", status,
                   f"many-to-one on prcode (validate='m:1'); {minfo['n_rows_matched']:,}/{minfo['n_rows']:,} rows matched ({rate:.4%}); "
                   f"unmatched prcodes: {minfo['n_unmatched_prcodes']} {minfo['unmatched_prcodes_sample']}; "
                   f"weight PSUs absent from this file: {minfo['n_weight_prcodes_absent_from_file']}")
            tot = weighted_totals_at_grain(merged, spec.grain if spec else "unknown")
            if tot:
                qc.add("weighted_totals", "INFO", "; ".join(f"{k}={v:,.0f}" if isinstance(v, float) else f"{k}={v}" for k, v in tot.items()))
                full = st.full_coverage_households
                if ctx.use_expectations and st.weighted_households_total_approx and full and spec and spec.households == full \
                        and "weighted_households_distinct_hhcode" in tot:
                    rel = abs(tot["weighted_households_distinct_hhcode"] / st.weighted_households_total_approx - 1)
                    qc.add("weighted_households_vs_readme", "PASS" if rel <= st.weighted_households_tolerance else "WARN",
                           f"{tot['weighted_households_distinct_hhcode']:,.0f} vs README ~{st.weighted_households_total_approx:,.0f} ({rel:.2%} off)")
            if st.weight_column in df.columns:
                both = merged[st.weight_column].notna() & merged["weight_psu"].notna()
                bad = int((both & ((merged[st.weight_column] - merged["weight_psu"]).abs() > 1e-6 * merged["weight_psu"].abs())).sum())
                qc.add("weight_copy_consistency", "PASS" if bad == 0 else "WARN",
                       f"file's own `{st.weight_column}` column vs weight file on {int(both.sum()):,} rows: {bad:,} differ")
            weight_input = merged if ctx.attach_weights else None
        elif "prcode" in df.columns:
            qc.add("weight_merge", "SKIP", f"weights unavailable: {ctx.weight_note}")
        else:
            qc.add("weight_merge", "SKIP", "file has no prcode")

        # ---- 9b. consistency checks (QC only) ---------------------------------------------------
        for r in run_product_checks(df, cfg.product_checks_for(key)):
            if r["status"] != "ok":
                qc.add("consistency_" + r["check"], "WARN", f"columns not found: {r['missing']}")
            else:
                sev = "WARN" if r["share"] > r["warn_share"] else "INFO"
                qc.add("consistency_" + r["check"], sev, f"{r['n_mismatch']:,} of {r['n_rows_checked']:,} rows differ ({r['share']:.2%}); "
                       f"{r['source']}. Rows were NOT changed.")

        # ---- 10. uniqueness at the grain -----------------------------------------------------
        if spec:
            keycols = [item_col if k == "ITEM" else k for k in spec.key]
            if None in keycols:
                qc.add("uniqueness", "WARN", f"grain key {list(spec.key)} needs an item column; none of {list(item_cands)} found")
            else:
                u = check_unique(df, keycols)
                if not u["checked"]:
                    qc.add("uniqueness", "WARN", u["reason"])
                elif u["unique"]:
                    qc.add("uniqueness", "PASS", f"{u['n_rows']:,} rows unique on {keycols} ({spec.grain}, key {spec.key_source})")
                else:
                    sev = "FAIL" if spec.key_source == "readme" else "WARN"
                    qc.add("uniqueness", sev, f"{u['n_rows_in_duplicate_groups']:,} rows in {u['n_duplicate_keys']:,} duplicated keys; "
                           f"{u['n_null_key_rows']:,} rows with null key part; example {u['example']} on {keycols} "
                           f"(key {spec.key_source}). Rows were NOT dropped.")
        else:
            qc.add("file_spec", "WARN", "file not in config/file_specs.yaml: grain unknown, uniqueness not asserted (add a spec)")
            for kc in (["hhcode"], ["hhcode", "idc"], ["prcode"]):
                if all(c in df.columns for c in kc):
                    u = check_unique(df, kc)
                    qc.add(f"exploratory_unique_{'+'.join(kc)}", "INFO", f"unique: {u['unique']}")

        # ---- 11. write ------------------------------------------------------------------------
        qc.rows_clean = len(df)
        out_df = weight_input if weight_input is not None else df
        cdir = ctx.out_dir / "cleaned"
        cdir.mkdir(parents=True, exist_ok=True)
        pq = cdir / f"{out_name}.parquet"
        out_df.to_parquet(pq, index=False)
        qc.outputs.append(str(pq.relative_to(ctx.out_dir)))
        if ctx.write_csv and len(out_df) <= st.csv_row_limit:
            cp = cdir / f"{out_name}.csv"
            out_df.to_csv(cp, index=False, encoding="utf-8-sig")
            qc.outputs.append(str(cp.relative_to(ctx.out_dir)))
        elif ctx.write_csv:
            qc.add("csv_output", "INFO", f"parquet only: {len(out_df):,} rows exceed the Excel/CSV row limit ({st.csv_row_limit:,})")
        if excluded_df is not None and len(excluded_df):
            sp = cdir / f"{out_name}__item_totals_excluded.parquet"
            excluded_df.to_parquet(sp, index=False)
            qc.outputs.append(str(sp.relative_to(ctx.out_dir)))
        vdf2 = vdf
        for c, d in derived_cols.items():
            if c not in set(vdf2["column"]):
                vdf2 = pd.concat([vdf2, pd.DataFrame([{"file": key, "column": c, "clean_column": c, "stata_type": "", "pandas_dtype_raw": "",
                                                       "variable_label": d, "label_set": "", "source": "derived_by_pipeline"}])], ignore_index=True)
        art["codebook_vars"].append(vdf2)
        art["codebook_vals"].append(valdf)

    except LFSPointerError as exc:
        if _is_weight_file(key, cfg):
            ctx.weight_note = f"weight file {path.name} failed: {exc}"
        qc.status, qc.error = "FAILED", str(exc)
        qc.add("lfs_pointer", "FAIL", str(exc))
        log.error("%s: %s", path.name, exc)
    except PipelineError as exc:
        if _is_weight_file(key, cfg):
            ctx.weight_note = f"weight file {path.name} failed: {type(exc).__name__}: {exc}"
        qc.status, qc.error = "FAILED", f"{type(exc).__name__}: {exc}"
        qc.add("fatal", "FAIL", qc.error)
        log.error("%s: %s", path.name, qc.error)
    except Exception as exc:  # unexpected: record, keep going with other files
        qc.status, qc.error = "FAILED", f"unexpected {type(exc).__name__}: {exc}"
        qc.add("fatal", "FAIL", qc.error)
        log.error("%s: %s\n%s", path.name, qc.error, traceback.format_exc())
    finally:
        same = sha256_file(path) == sha_before
        qc.add("original_unchanged", "PASS" if same else "FAIL", "sha256 identical before and after the run" if same else "SOURCE FILE CHANGED DURING RUN")
    apply_reviewed_exceptions(qc, cfg.reviewed_exceptions)
    return qc


# ------------------------------------------------------------------------------------------------
def run_pipeline(data_dir: Path, out_dir: Path, config_dir: Path | None = None, only: list[str] | None = None,
                 write_csv: bool = True, attach_weights: bool = False, probe_rows: int | None = "default",  # type: ignore[assignment]
                 readme: Path | None = None, force_expectations: bool = False, fail_fast: bool = False) -> RunResult:
    data_dir, out_dir = Path(data_dir).resolve(), Path(out_dir).resolve()
    if not data_dir.is_dir():
        raise SystemExit(f"--data-dir {data_dir} is not a directory")
    cfg = load_config(config_dir)
    if any(p.parent.resolve() == out_dir for p in discover_dta_files(data_dir)):
        raise SystemExit(f"--out-dir {out_dir} is a folder that holds source .dta files; choose a different output folder "
                         "(the originals must never be written next to or over)")
    paths = discover_dta_files(data_dir, exclude_dirs=[out_dir])
    if only:
        wanted = {o.lower().removesuffix(".dta") for o in only}
        paths = [p for p in paths if file_key(p) in wanted]
    result = RunResult(out_dir=out_dir)
    if not paths:
        raise SystemExit(f"no .dta files found under {data_dir}")

    docs = find_local_docs(data_dir)
    readme_path = Path(readme) if readme else docs["readme"]
    use_exp = bool(readme_path) or force_expectations
    ctx = RunContext(config=cfg, out_dir=out_dir, use_expectations=use_exp, write_csv=write_csv, attach_weights=attach_weights,
                     probe_rows=cfg.settings.extended_missing_probe_rows if probe_rows == "default" else probe_rows)
    (out_dir / "qc").mkdir(parents=True, exist_ok=True)
    fh = logging.FileHandler(out_dir / "qc" / "run.log", mode="w", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(fh)

    g = result.global_checks
    g.append(Check("readme_expectations", "INFO" if use_exp else "SKIP",
                   f"README found at {readme_path}: row/household expectation checks ON" if readme_path else
                   ("README not found; checks forced ON" if force_expectations else "no README found near the data folder: row/household expectation checks skipped (use --readme or --force-expectations)")))
    if docs["stata_to_csv"]:
        g.append(Check("stata_to_csv_py", "INFO", f"found {docs['stata_to_csv']}; its label overrides are NOT parsed automatically. "
                       "config/label_overrides.yaml is seeded from README 9.13; compare it with that script manually."))
    names = assign_output_names(paths, data_dir)
    dups = [n for n in names.values() if "__" in n]
    if dups:
        g.append(Check("duplicate_stems", "WARN", f"same file stem in several folders; outputs renamed: {dups}"))

    # weight file first
    paths.sort(key=lambda p: (not _is_weight_file(file_key(p), cfg), str(p).lower()))
    art = {"codebook_vars": [], "codebook_vals": [], "sentinel_log": [], "structural_log": [], "flagged_items": [], "item_audits": {}}
    log.info("found %d .dta files under %s", len(paths), data_dir)
    for p in paths:
        fq = process_file(p, names[p], data_dir, ctx, art)
        result.files.append(fq)
        if fail_fast and fq.status == "FAILED":
            break

    found_keys = {file_key(p) for p in paths}
    if ctx.weights is None:
        wkeys = [k for k in found_keys if _is_weight_file(k, cfg)]
        g.append(Check("weight_file", "WARN", ("weight file present but unusable: " if wkeys else "no weight file found: ") + ctx.weight_note))
    else:
        g.append(Check("weight_file", "PASS", f"{len(ctx.weights):,} PSU weights loaded; prcode unique"))
    if use_exp and not only:
        missing = sorted(set(cfg.file_specs) - found_keys)
        if missing:
            g.append(Check("expected_files_missing", "WARN", f"README lists these files but they were not found: {missing}"))
        g.append(Check("file_count", "INFO", f"{len(paths)} .dta files found (README says 26)"))

    cb = out_dir / "codebook"
    cb.mkdir(parents=True, exist_ok=True)
    if art["codebook_vars"]:
        pd.concat(art["codebook_vars"], ignore_index=True).to_csv(cb / "codebook_variables.csv", index=False, encoding="utf-8-sig")
        pd.concat(art["codebook_vals"], ignore_index=True).to_csv(cb / "codebook_values.csv", index=False, encoding="utf-8-sig")
    if art["codebook_vals"]:
        sp = {(rule.file, c, int(code)) for rule in cfg.sentinels for c in rule.columns for code in rule.codes}
        st_ = {(rule.file, c, int(code)) for rule in cfg.structural_codes for c in rule.columns for code in rule.codes}
        dec = {(d.file, d.column, c): d.decision for d in cfg.dk_decisions for c in d.codes}
        dk = find_dk_label_candidates(pd.concat(art["codebook_vals"], ignore_index=True), sp, st_, dec)
        dk.to_csv(out_dir / "qc" / "dk_label_candidates.csv", index=False)
        n_new = int((dk["configured_as"] == "NOT configured (review)").sum()) if len(dk) else 0
        g.append(Check("dk_label_candidates", "WARN" if n_new else "INFO",
                       f"{len(dk)} (file, column, code) value labels mention don't-know/refused; {n_new} are neither a sentinel rule nor a recorded decision "
                       "(config/sentinels.yaml, config/dk_decisions.yaml). See qc/dk_label_candidates.csv."))
    for name, audit in art["item_audits"].items():
        audit.to_csv(out_dir / "qc" / f"item_code_audit__{name}.csv", index=False)
    info = {"timestamp": datetime.now().isoformat(timespec="seconds"), "data_dir": str(data_dir), "out_dir": str(out_dir),
            "pipeline_version": __version__, "pandas": pd.__version__, "readme": str(readme_path) if readme_path else None}
    write_reports(out_dir / "qc", result.files, g, info, art["sentinel_log"], art["structural_log"], art["flagged_items"])
    log.removeHandler(fh)
    fh.close()
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="HIES 2024-25 Phase 1: cleaning + QC (read-only on the .dta originals).")
    ap.add_argument("--data-dir", default=str(DATA_DIR), help="folder with .dta files (searched recursively). Default: DATA_DIR constant")
    ap.add_argument("--out-dir", default="outputs", help="where cleaned files, codebook and QC are written (default ./outputs)")
    ap.add_argument("--config-dir", default=None, help="folder with the YAML configs (default: ./config next to src/)")
    ap.add_argument("--only", nargs="*", help="process only these file stems, e.g. --only weight sec_05m4_fies")
    ap.add_argument("--readme", default=None, help="path to the README (enables row/household expectation checks)")
    ap.add_argument("--force-expectations", action="store_true", help="run README expectation checks even without a local README")
    ap.add_argument("--no-csv", action="store_true", help="write parquet only")
    ap.add_argument("--attach-weights", action="store_true", help="add a `weight_psu` column (merged m:1 on prcode) to cleaned outputs")
    ap.add_argument("--probe-rows", type=int, default=None, help="rows per file for the extended-missing probe (0 = all; default from settings.yaml)")
    ap.add_argument("--fail-fast", action="store_true", help="stop at the first failed file")
    ap.add_argument("-q", "--quiet", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.WARNING if a.quiet else logging.INFO, format="%(levelname)s %(message)s")
    probe = "default" if a.probe_rows is None else (None if a.probe_rows == 0 else a.probe_rows)
    res = run_pipeline(Path(a.data_dir), Path(a.out_dir), Path(a.config_dir) if a.config_dir else None, a.only,
                       not a.no_csv, a.attach_weights, probe, Path(a.readme) if a.readme else None, a.force_expectations, a.fail_fast)  # type: ignore[arg-type]
    nf = sum(f.status == "FAILED" for f in res.files)
    nfail = sum(f.count("FAIL") for f in res.files) + sum(c.status == "FAIL" for c in res.global_checks)
    nwarn = sum(f.count("WARN") for f in res.files) + sum(c.status == "WARN" for c in res.global_checks)
    print(f"\n{len(res.files)} files processed | {nf} failed | {nfail} FAIL checks | {nwarn} WARN checks")
    print(f"QC report: {res.out_dir / 'qc' / 'qc_report.md'}")
    for f in res.files:
        if f.status == "FAILED":
            print(f"  FAILED {f.file}: {f.error}")
    return 1 if (nf or nfail) else 0


if __name__ == "__main__":
    sys.exit(main())
