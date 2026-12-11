"""Phase 1 tests. Synthetic fixtures only; no real HIES data needed."""
from __future__ import annotations

import hashlib
import warnings

import numpy as np
import pandas as pd
import pytest

from src.cleaning import apply_sentinels, exclude_item_totals, profile_non_amount_codes
from src.clean_hies import run_pipeline
from src.codebook import find_dk_label_candidates
from src.config import Config, ItemFileConfig, NonAmountCode, SentinelRule, load_config, validate_sentinel_rules
from src.qc import FileQC, apply_reviewed_exceptions
from src.errors import ConfigError, LFSPointerError, PipelineAssertionError
from src.io_utils import detect_lfs_pointer, read_dta
from src.keys import derive_or_validate_hhcode
from src.weights import load_weights, merge_weights

from .synthetic import LFS_TEXT, make_folder


# 1 ---------------------------------------------------------------------------------------------
def test_lfs_pointer_detected_and_refused(tmp_path):
    ptr = tmp_path / "sec_6a_consum_exp.dta"
    ptr.write_text(LFS_TEXT)
    info = detect_lfs_pointer(ptr)
    assert info and info["real_size_bytes"] == 138_000_000 and info["oid"].startswith("abab")
    with pytest.raises(LFSPointerError, match="git lfs pull"):
        read_dta(ptr)
    real = tmp_path / "real.dta"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pd.DataFrame({"a": [1]}).to_stata(real, write_index=False)
    assert detect_lfs_pointer(real) is None  # a real Stata file is never mistaken for a pointer


# 2 ---------------------------------------------------------------------------------------------
def test_hhcode_derivation_validation_and_collision_guard():
    # derive when missing (int64, exact)
    df = pd.DataFrame({"prcode": [11021001, 60011001], "hhno": [1, 16]})
    out, info = derive_or_validate_hhcode(df.copy())
    assert info["status"] == "derived" and out["hhcode"].dtype == "Int64"
    assert out["hhcode"].tolist() == [11021001001, 60011001016]

    # float-stored hhcode: validated after the int cast; null cells backfilled
    f = pd.DataFrame({"prcode": [11021001, 11021001], "hhno": [1, 2], "hhcode": [11021001001.0, np.nan]})
    out, info = derive_or_validate_hhcode(f)
    assert info["status"] == "validated_and_backfilled" and info["n_backfilled"] == 1
    assert out["hhcode"].tolist() == [11021001001, 11021001002]

    # formula violated -> assertion BEFORE any backfill
    bad = pd.DataFrame({"prcode": [11021001], "hhno": [1], "hhcode": [11021001002.0]})
    with pytest.raises(PipelineAssertionError, match="hhcode != prcode"):
        derive_or_validate_hhcode(bad)

    # hhno >= 1000 would collide with the *1000 packing
    with pytest.raises(PipelineAssertionError, match="collide"):
        derive_or_validate_hhcode(pd.DataFrame({"prcode": [11021001], "hhno": [1000]}))

    # non-integer id values are refused, not rounded
    with pytest.raises(PipelineAssertionError, match="non-integer"):
        derive_or_validate_hhcode(pd.DataFrame({"prcode": [11021001.5], "hhno": [1]}))


# 3 ---------------------------------------------------------------------------------------------
def test_sentinels_are_scoped_to_file_and_column():
    rule = SentinelRule(file="sec_05m4_fies", columns=("q1", "q2"), codes=(98, 99))
    cfg = Config(sentinels=[rule])
    df = pd.DataFrame({"q1": [1, 98, 99, 2], "q2": [98, 2, 2, 2], "age": [98, 99, 30, 98], "q3": [98, 98, 1, 1]})

    # a different file gets no rules at all -> untouched
    other = df.copy()
    assert apply_sentinels(other, cfg.sentinels_for("sec_02c_ict")) == [] and other.equals(df)

    # the configured file: only q1/q2 change, with exact per-column, per-code counts
    log = apply_sentinels(df, cfg.sentinels_for("sec_05m4_fies"))
    counts = {(r["column"], r["code"]): r["n_replaced"] for r in log}
    assert counts == {("q1", 98): 1, ("q1", 99): 1, ("q2", 98): 1, ("q2", 99): 0}
    assert df["q1"].isna().tolist() == [False, True, True, False]
    assert df["q2"].isna().tolist() == [True, False, False, False]
    assert df["age"].tolist() == [98, 99, 30, 98] and df["q3"].tolist() == [98, 98, 1, 1]  # not configured: raw
    assert df["q1__sentinel"].tolist()[1:3] == [98, 99]  # audit column keeps WHICH code it was

    # missing column is reported, not silently ignored; duplicate (file, column) rules are rejected
    assert apply_sentinels(pd.DataFrame({"x": [1]}), [rule])[0]["status"] == "column_not_found"
    with pytest.raises(ConfigError):
        validate_sentinel_rules([rule, SentinelRule(file="sec_05m4_fies", columns=("q1",), codes=(98,))])

    # the shipped config: DK rules keyed by (file, column); decisions never overlap rules; 4B child-id codes are structural
    real = load_config()
    pairs = {(r.file, c, int(k)) for r in real.sentinels for c in r.columns for k in r.codes}
    assert ("sec_04d_pre_post_natal", "s4dq14", 99) in pairs and ("sec_03b_immunisation", "s3bq10", 4) not in pairs
    assert not pairs & {(d.file, d.column, c) for d in real.dk_decisions for c in d.codes}
    assert any(r.file == "sec_04b_maternityhistory" and "s4bq08" in r.columns for r in real.structural_codes)
    # DK label scan: 'dk' is found, but item names such as "refuse/waste collection" are not mistaken for "refused"
    labels = pd.DataFrame({"file": ["f"] * 3, "column": ["c", "c", "c"], "code": [3, 4, 5],
                           "label_raw": ["dk", "charges for refuse/waste collection", "refused"],
                           "label_effective": ["dk", "charges for refuse/waste collection", "refused"], "label_source": ["stata"] * 3})
    assert find_dk_label_candidates(labels, set(), set())["code"].tolist() == [3, 5]


# 4 ---------------------------------------------------------------------------------------------
def test_item_totals_excluded_and_undocumented_flagged_not_dropped():
    cfg = ItemFileConfig(file="sec_6a_consum_exp", item_column=("itc",), total_codes=(1000, 1001, 2000, 5002),
                         header_codes=(11200, 45200), header_multiples=(1000,), flag_multiples=(100,),
                         value_column="c02", non_amount_codes=(NonAmountCode(804, "yes_no", (1, 2)),))
    df = pd.DataFrame({"hhcode": [1] * 9, "itc": [11101, 11102, 1000, 1001, 5002, 12000, 11100, 11200, 45200],
                       "v1": range(9), "c02": [1, 1, 1, 1, 1, 1, 1, 1, 1]})
    kept, excluded, info = exclude_item_totals(df, cfg, "itc")
    assert sorted(excluded["itc"]) == [1000, 1001, 5002, 11200, 12000, 45200]  # README totals + questionnaire headers (x00!) + '*000' rule
    assert info["excluded_questionnaire_headers"] == [11200, 45200] and info["excluded_by_header_rule"] == [12000]
    assert sorted(kept["itc"]) == [11100, 11101, 11102]               # 11100 undocumented here: only FLAGGED, still present
    assert info["flagged_candidates"] == [11100]
    assert len(kept) + len(excluded) == len(df)

    # non-amount codes: counted, and the allowed-value check reports (never changes) offending cells
    t = pd.DataFrame({"code": [804, 804, 801], "c02": [1.0, 7.0, 500.0]})
    rec = profile_non_amount_codes(t, cfg, "code")[0]
    assert rec["n_rows"] == 2 and rec["n_outside_allowed"] == 1 and rec["outside_examples"] == [7.0] and t["c02"].tolist() == [1.0, 7.0, 500.0]


# 5 ---------------------------------------------------------------------------------------------
def test_weight_merge_is_many_to_one_and_duplicate_prcode_fails():
    w = load_weights(pd.DataFrame({"prcode": [10, 20, 30], "weight": [100.0, 200.0, 300.0]}))
    data = pd.DataFrame({"hhcode": [1, 2, 3, 4, 5], "prcode": [10, 10, 20, 99, 30]})  # many rows per PSU + 1 unmatched
    merged, info = merge_weights(data, w)
    assert len(merged) == len(data) and merged["hhcode"].tolist() == [1, 2, 3, 4, 5]  # no row multiplication, order kept
    assert info["n_unmatched_prcodes"] == 1 and info["unmatched_prcodes_sample"] == [99]
    assert info["match_rate_rows"] == pytest.approx(0.8)
    assert merged["weight_psu"].tolist()[:3] == [100.0, 100.0, 200.0]

    with pytest.raises(PipelineAssertionError, match="not unique"):
        load_weights(pd.DataFrame({"prcode": [10, 10, 20], "weight": [1.0, 2.0, 3.0]}))


# 6 ---------------------------------------------------------------------------------------------
def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_end_to_end_synthetic_folder(tmp_path):
    data = make_folder(tmp_path)
    before = {p.name: _sha(p) for p in data.iterdir()}
    out = tmp_path / "outputs"
    res = run_pipeline(tmp_path, out)

    # originals byte-identical; every file reported, the LFS pointer as a clear failure
    assert before == {p.name: _sha(p) for p in data.iterdir()}
    by = {f.file: f for f in res.files}
    assert len(by) == 11 and by["sec_7.dta"].status == "FAILED" and "git lfs pull" in by["sec_7.dta"].error
    assert all(f.status == "OK" for n, f in by.items() if n != "sec_7.dta")
    assert (out / "qc" / "qc_report.md").exists() and (out / "codebook" / "codebook_variables.csv").exists()

    # hhcode derived for the file that lacks it; integer dtype; Islamabad flag from integer prcode
    waste = pd.read_parquet(out / "cleaned" / "sec_05m3_wastemanagment.parquet")
    assert waste["hhcode"].dtype == "Int64" and waste["hhcode"].iloc[0] == 11021001001
    assert waste["is_islamabad"].sum() == 3 and waste["note"].isna().sum() >= 4  # '', ' NULL' -> NA, no zero-fill
    # quater -> quarter
    si = pd.read_parquet(out / "cleaned" / "section_info.parquet")
    assert "quarter" in si.columns and "quater" not in si.columns

    # FIES: scoped sentinels with exact counts; unrelated 98 untouched; roster parent-id 98/99 kept raw
    fies = pd.read_parquet(out / "cleaned" / "sec_05m4_fies.parquet")
    assert fies["q1"].isna().sum() == 2 and fies["q2"].isna().sum() == 1 and (fies["age_like"] == 98).all()
    ros = pd.read_parquet(out / "cleaned" / "plist_roster.parquet")
    assert (ros["s1aq08"] == 99).all() and (ros["s1aq09"] == 98).all()

    # item file: totals excluded to a sidecar, flagged code kept and reported; weights attach only for QC
    c6 = pd.read_parquet(out / "cleaned" / "sec_6a_consum_exp.parquet")
    assert set(c6["itc"]) == {11101, 11102, 77700} and "weight_psu" not in c6.columns
    side = pd.read_parquet(out / "cleaned" / "sec_6a_consum_exp__item_totals_excluded.parquet")
    assert 45200 in set(side["itc"])                                   # questionnaire header (x00), not caught by the *000 rule
    flagged = pd.read_csv(out / "qc" / "flagged_item_codes.csv")
    assert flagged["code"].tolist() == [77700]
    qc6 = {c.name: c for c in by["sec_6a_consum_exp.dta"].checks}
    assert qc6["weight_merge"].status == "PASS" and qc6["uniqueness"].status == "PASS"
    assert "NOT summed" in qc6["weighted_totals"].detail

    # questionnaire-derived structural codes are counted, never replaced; age 99 stays a real value
    sc = pd.read_csv(out / "qc" / "structural_codes_counts.csv")
    n = lambda col, code: int(sc[(sc["column"] == col) & (sc["code"] == code)]["n_rows"].iloc[0])
    assert n("s1aq51", 99) == 12 and n("s1aq08", 99) == 36 and n("s1aq07", 98) == 12
    assert (ros["s1aq51"] == 99).sum() == 12 and (ros["s1aq52"] == 0).all()

    # 8A: yes/no code 804 holding 7 is reported (WARN) and left untouched; 11AB: a*b=c mismatches reported, rows unchanged
    q8 = {c.name: c for c in by["sec_8a.dta"].checks if c.name == "non_amount_code"}
    assert q8["non_amount_code"].status in ("WARN", "INFO")
    assert any(c.name == "non_amount_code" and c.status == "WARN" and "804" in c.detail for c in by["sec_8a.dta"].checks)
    nf = pd.read_parquet(out / "cleaned" / "sec_11ab_nonagri.parquet")
    assert 220 not in set(nf["code"]) and len(nf) == 6                 # total row 220 excluded
    pc = [c for c in by["sec_11ab_nonagri.dta"].checks if c.name.startswith("consistency_")][0]
    assert "3 of 6 rows differ" in pc.detail and pc.status == "WARN"   # code 202 (50*6=300 != 999) in each of 3 households

    # DK label scan: FIES override labels are 'configured'; an unconfigured Don't-Know label is surfaced for review
    dk = pd.read_csv(out / "qc" / "dk_label_candidates.csv")
    assert (dk[dk["file"] == "sec_05m4_fies"]["configured_as"] == "sentinel_rule").all()
    unc = dk[dk["configured_as"].str.startswith("NOT")]
    assert unc["column"].tolist() == ["s5m3q03"]

    # configured DK rules fire only where configured; unconfigured DK-looking reasons (s3bq10 4-6) stay raw; originals audited
    imm = pd.read_parquet(out / "cleaned" / "Sec_03b_immunisation.parquet")
    assert imm["s3bq02"].isna().sum() == 2 and imm["s3bq02__sentinel"].dropna().tolist() == [3, 3]
    assert imm["s3bq06"].tolist()[0] == 5 and imm["s3bq06"].isna().sum() == 2 and imm["s3bq10"].tolist() == [4, 5, 6, 1]

    # 11AB: the corrected person-level key is unique in the fixture
    assert [c for c in by["sec_11ab_nonagri.dta"].checks if c.name == "uniqueness"][0].status == "PASS"

    # reviewed exceptions: downgrade only while the recorded detail still matches
    q = FileQC(file="sec_02c_ict.dta", key="sec_02c_ict", rel_path="")
    q.add("uniqueness", "FAIL", "0 rows in 0 duplicated keys; 1 rows with null key part; example None")
    q.add("uniqueness", "FAIL", "0 rows in 0 duplicated keys; 7 rows with null key part; example None")
    apply_reviewed_exceptions(q, load_config().reviewed_exceptions)
    assert [c.status for c in q.checks] == ["REVIEWED", "FAIL"]          # 7 rows is a NEW problem: still FAIL

    # codebook: reversed region label is overridden, raw label preserved
    vals = pd.read_csv(out / "codebook" / "codebook_values.csv")
    reg = vals[(vals["file"] == "sec_04e_decisionmaking") & (vals["column"] == "region")].set_index("code")
    assert reg.loc[1, "label_raw"] == "urban" and reg.loc[1, "label_effective"] == "rural"
    assert reg.loc[2, "label_effective"] == "urban"
