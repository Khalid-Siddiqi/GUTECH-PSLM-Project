"""Builds a tiny HIES-shaped folder of REAL .dta files (plus a Git LFS pointer) for tests. Synthetic data only."""
from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd

PRCODES = [11021001, 11021005, 21011002, 60011001]  # KP urban, KP, Punjab, Islamabad (first digit 6)
HH_PER_PSU = 3
LFS_TEXT = "version https://git-lfs.github.com/spec/v1\noid sha256:" + "ab" * 32 + "\nsize 138000000\n"


def _write(df: pd.DataFrame, path: Path, **kw) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # int64 -> float64 ValueWarning for 11-digit hhcode, like the real files
        df.to_stata(path, write_index=False, **kw)


def household_frame() -> pd.DataFrame:
    rows = [(p, h) for p in PRCODES for h in range(1, HH_PER_PSU + 1)]
    df = pd.DataFrame(rows, columns=["prcode", "hhno"])
    df["hhcode"] = df["prcode"].astype("int64") * 1000 + df["hhno"]  # becomes float64 in .dta, as in the real data
    df["province"] = np.where(df["prcode"] // 10_000_000 == 6, 2, df["prcode"] // 10_000_000)
    df["region"] = 1
    return df


def make_folder(root: Path, with_readme: bool = False) -> Path:
    d = root / "Stata data"
    d.mkdir(parents=True, exist_ok=True)
    hh = household_frame()
    base = hh[["hhcode", "prcode", "hhno", "province", "region"]]

    _write(pd.DataFrame({"prcode": PRCODES, "weight": [439.7, 439.7, 1477.0, 2012.5]}), d / "weight.dta")

    si = base.copy()
    si["quater"] = 1
    si["fstatus"] = 1
    _write(si, d / "section_info.dta")

    persons = []
    for _, r in base.iterrows():
        for idc in (1, 2, 51):
            persons.append({**r.to_dict(), "idc": idc, "s1aq07": 98 if idc == 1 else 2, "s1aq08": 99, "s1aq09": 98,
                            "s1aq51": 99 if idc == 2 else 30, "s1aq52": 0, "s1aq53": 0, "s1aq54": 0, "quarter": 1, "weight": float(dict(zip(PRCODES, [439.7, 439.7, 1477.0, 2012.5]))[r["prcode"]])})
    _write(pd.DataFrame(persons), d / "plist_roster.dta")

    waste = base[["prcode", "hhno"]].copy()  # NO hhcode column, like sec_05m3_wastemanagment
    waste["s5m3q01"] = 1
    waste["note"] = [" NULL", "", "ok  "] * (len(waste) // 3)
    waste["s5m3q03"] = pd.Categorical(["daily"] * (len(waste) - 1) + ["Don't Know"], categories=["_", "daily", "Don't Know"])
    _write(waste, d / "sec_05m3_wastemanagment.dta")

    fies = base.copy()
    fies["quater"] = 2
    for i in range(1, 9):
        fies[f"q{i}"] = 2
    fies.loc[0, "q1"] = 98
    fies.loc[1, "q1"] = 99
    fies.loc[2, "q2"] = 99
    fies["age_like"] = 98  # NOT a configured column: must stay 98
    _write(fies, d / "sec_05m4_fies.dta")

    items = []
    for _, r in base.iterrows():
        for itc in (11101, 11102, 77700, 45200, 1000, 1001, 2000, 12000, 5002):
            items.append({"hhcode": r["hhcode"], "prcode": r["prcode"], "hhno": r["hhno"], "itc": itc, "v1": 10.0 * (itc % 7)})
    _write(pd.DataFrame(items), d / "sec_6a_consum_exp.dta")

    t8 = []
    for _, r in base.iterrows():
        for code, c02 in ((800, 5000.0), (801, 1200.0), (810, 3.0), (811, 1.0), (804, 2.0)):
            t8.append({"hhcode": r["hhcode"], "prcode": r["prcode"], "hhno": r["hhno"], "code": code, "c02": c02})
    t8[-1]["c02"] = 7.0  # a yes/no code (804) holding 7: must be reported, not changed
    _write(pd.DataFrame(t8), d / "sec_8a.dta")

    nf = []
    for _, r in base.iloc[:3].iterrows():
        for code, (a, b, c) in ((201, (100.0, 12.0, 1200.0)), (202, (50.0, 6.0, 999.0)), (220, (0.0, 0.0, 2199.0))):
            nf.append({"hhcode": r["hhcode"], "prcode": r["prcode"], "hhno": r["hhno"], "idc": 51, "sheetno": 1, "code": code,
                       "s11a": a, "s11b": b, "s11c": c})
    _write(pd.DataFrame(nf), d / "sec_11ab_nonagri.dta")

    imm = base.iloc[:4][["hhcode", "prcode", "hhno"]].copy()
    imm["idc"] = 3
    imm["s3bq02"] = [1, 2, 3, 3]          # yes/no/DK question: 3 = dk  (a configured sentinel)
    imm["s3bq06"] = [5, 99, 12, 99]       # days after birth: 99 = dk
    imm["s3bq10"] = [4, 5, 6, 1]          # reasons: 4-6 look like DK but are real answers (NOT configured)
    _write(imm, d / "Sec_03b_immunisation.dta")

    e = pd.DataFrame({"hhcode": base["hhcode"], "prcode": base["prcode"], "hhno": base["hhno"], "idc": 51,
                      "region": pd.Categorical(["urban"] * len(base), categories=["_", "urban", "rural"])})
    _write(e, d / "Sec_04e_decisionmaking.dta", variable_labels={"region": "Region"})

    (d / "sec_7.dta").write_text(LFS_TEXT)  # Git LFS pointer masquerading as a .dta
    if with_readme:
        (root / "README.md").write_text("# HIES (synthetic README stub)\n")
    return d
