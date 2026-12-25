"""Household assets (wealth) in HIES 2024-25: one row per household, asset values in rupees.

The six asset types follow Ghani (2014), "Emerging Middle Class in Pakistan", Table 9 (PSLM 2010-11):
    A1 Agricultural land     expected sale value of agricultural land owned
    A2 Residence             value of completed or under-construction residential buildings owned
    A3 Other property        non-agricultural land and commercial buildings owned
    A4 Animals               sale value of animals owned now (cattle, buffalo, poultry, sheep, horses ...)
    A5 Durables              market value of durables owned
    A6 Savings & jewellery   net savings, gold/silver/jewellery, shares and other securities

Where each comes from, and what had to be filled in (see README.md for the reasons and the sizes):
    A1  Section 9A code 901, Q6 "if you want to sell ... how much do you expect". PLUS farm land: Section 9A tells the
        enumerator not to repeat land already on the agricultural sheet (Section 10A), and 10A records acres only.
        Owned acres in 10A (Q102) beyond the acres in 9A are valued at the median 9A price per acre in the same
        district (stratum), else division, else province.
    A2  Section 9A code 903, Q6. PLUS owner-occupiers (Section 5M1 Q1 = 1 or 2) who report no residential building:
        given the median 9A home value of reporting owner-occupiers of the same class, in the same division and area.
    A3  Section 9A codes 902 + 904, Q6.
    A4  Section 10B column A "expected value of presently owned animals", codes 151-160 (165 = total if no items).
    A5  Section 7 asks how many of 35 items the household owns now (col. B) but NOT their value. Each item is valued at
        its median resale price in the survey itself: the amount received when households sold that item in the last
        year (col. C) ÷ number sold (col. A - col. B, at least 1).
    A6  Section 9B codes 951 (net savings now) + 955 (gold, silver, jewellery) + 958 (stocks, shares, bonds).
    Loans owed now (9B code 963) are kept separately as a liability.

Two versions are built:
    *_rs        complete: the reported values plus the two fills above (farm land, owner-occupied homes)
    *_rep_rs    reported only: Section 9A values as reported (A1, A2), comparable with Ghani's PSLM 2010-11 table
A5 is always the resale-price valuation, because 2024-25 has no reported durable values.

Corrections to reported values:
    - 9A Q2 "is all or part of this property owned now?" is "no" for 1,268 households that still give a sale value
      for their residence; 1,172 of them are owner-occupiers in Section 5M1. A Q6 value is therefore kept unless
      the property was sold during the year (Q3a > 0) and is not owned now.
    - One jewellery value of Rs 440,000,308 (household spending $13 a day per person) is read as Rs 440,000.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parent
RAW = ROOT / "HIES 2024_2025" / "Stata data"
TAB, FIG = HERE / "tables", HERE / "charts"
TAB.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT / "hiespk" / "src"))
from hiespk import load_parameters                                   # noqa: E402

# ----------------------------------------------------------------------------------------------- money and classes
par = load_parameters()
cpi = par[par.parameter == "cpi"].set_index("year").value
ppp23 = par[(par.parameter == "ppp_private_consumption") & (par.year == 2023)].value.item()
CPI_HIES = (cpi[2024] + cpi[2025]) / 2
RS_PER_USD23 = ppp23 * CPI_HIES / cpi[2023]                         # about Rs 67.96 per 2023 PPP $
DAYS = 365 / 12
CUTS = np.array([3, 6, 10, 20]) * DAYS * RS_PER_USD23                # Rs per person per month
CLASS_NAMES = ["Lower", "Lower-middle", "Middle", "Upper-middle", "Upper"]
CLASS_RANGES = ["< $3", "$3–6", "$6–10", "$10–20", "> $20"]

# Ghani (2014) lines: $2 / $4 / $10 a day in 2005 PPP, $1 = Rs 41.50 in 2010-11, carried to 2024-25 by the CPI
# (see memory note / Experiment 3 README): Rs 154.18 per 2005 $.
RS_PER_USD05 = 41.50 * CPI_HIES / ((cpi[2010] + cpi[2011]) / 2)
GHANI_CUTS = np.array([2, 4, 10]) * DAYS * RS_PER_USD05
GHANI_NAMES = ["LC", "LMC", "UMC", "UC"]

ASSETS = ["A1", "A2", "A3", "A4", "A5", "A6"]
ASSET_NAMES = {"A1": "Agricultural land", "A2": "Residence", "A3": "Other property", "A4": "Animals",
               "A5": "Durables", "A6": "Savings & jewellery"}
ASSET_LONG = {"A1": "A1 Agricultural land", "A2": "A2 Residence", "A3": "A3 Other property (non-agri land, commercial)",
              "A4": "A4 Animals", "A5": "A5 Durables", "A6": "A6 Savings & jewellery"}


def read(name, cols=None):
    df = pd.read_stata(RAW / name, convert_categoricals=False, columns=cols)
    if "hhcode" in df:
        df["hhcode"] = df.hhcode.round().astype("int64")
    return df


def wmedian(x, w):
    o = np.argsort(x)
    x, w = np.asarray(x)[o], np.asarray(w)[o]
    c = np.cumsum(w)
    return x[np.searchsorted(c, c[-1] / 2)]


def cell_median(values, donor_keys, target_keys, min_n=10):
    """Median of `values` (donor rows) in the cell of each target row: the first key level, from finest to coarsest,
    whose cell has at least min_n donors. Each key level is a DataFrame of grouping columns."""
    key = lambda df: df.astype(str).agg("|".join, axis=1)
    out = pd.Series(np.nan, index=target_keys[0].index)
    for dk, tk in zip(donor_keys, target_keys):
        g = values.groupby(key(dk).to_numpy())
        med = g.median()[g.size() >= min_n]
        out = out.fillna(pd.Series(key(tk).map(med).to_numpy(), index=out.index))
    return out


# ----------------------------------------------------------------------------------------------- households
d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False,
                usecols=["hhcode", "prcode", "region", "province", "weight", "hhsize", "exp_per_person"])
d["hhcode"] = d.hhcode.astype("int64")
d = d.set_index("hhcode")
d["cls"] = np.searchsorted(CUTS, d.exp_per_person, side="right") + 1
d["gcls"] = np.searchsorted(GHANI_CUTS, d.exp_per_person, side="right") + 1
d["stratum"] = d.prcode // 100_000            # district for rural PSUs, division x 10 for urban PSUs
d["division"] = d.prcode // 1_000_000
d["prov"] = d.prcode // 10_000_000
pos = lambda s: s.fillna(0).clip(lower=0)
NOTE = {}                                     # counts quoted in the README

# ----------------------------------------------------------------------------------------------- Section 9A: land and buildings
p9 = read("sec_9a.dta")
p9 = p9[p9.code.isin([901, 902, 903, 904])].copy()
sold_gone = (p9.s9aq02a == 2) & (p9.s9aq03a.fillna(0) > 0)
p9["val"] = np.where(sold_gone, 0, pos(p9.s9aq06))
NOTE["flag_fixed_903"] = int(((p9.code == 903) & (p9.s9aq02a == 2) & (p9.val > 0)).sum())
v9 = p9.pivot_table(index="hhcode", columns="code", values="val", aggfunc="sum").reindex(d.index).fillna(0)
acres9 = p9[(p9.code == 901) & (p9.val > 0)].set_index("hhcode").s9aq02b.reindex(d.index)

# A1 fill: owned farm land on the agricultural sheet (10A Q102; Q109a when Q102 is missing or implausible)
a10 = read("sec_10a_agrisheet.dta", ["hhcode", "code", "s10c1"])
q102 = a10[a10.code == 102].groupby("hhcode").s10c1.max().reindex(d.index)
q109 = a10[a10.code == 109].groupby("hhcode").s10c1.max().reindex(d.index)
acres10 = q102.where(q102.notna() & (q102 <= 1000), q109).fillna(0).clip(lower=0)
has9_no_acres = (v9[901] > 0) & ~(acres9.fillna(0) > 0)      # value given without acres: cannot tell the overlap
extra_acres = (acres10 - acres9.fillna(0)).clip(lower=0).where(~has9_no_acres, 0)
ok = (v9[901] > 0) & (acres9 > 0)
ppa = (v9[901] / acres9)[ok]                                   # Rs per acre, reported
lev = [["stratum"], ["division"], ["prov"], ["region"]]
price_acre = cell_median(ppa, [d.loc[ok, L] for L in lev], [d[L] for L in lev])
d["land_fill_rs"] = (extra_acres * price_acre).fillna(0)
NOTE["farm_land_filled"] = int((d.land_fill_rs > 0).sum())

# A2 fill: owner-occupiers with no residential building value
h = read("sec_05m1_housingchar.dta", ["prcode", "hhno", "s5m1q01"])
h["hhcode"] = h.prcode.astype("int64") * 1000 + h.hhno.astype("int64")
owner_occ = h.set_index("hhcode").s5m1q01.reindex(d.index).isin([1, 2])
need = owner_occ & (v9[903] <= 0)
donor = owner_occ & (v9[903] > 0)
lev = [["cls", "division", "region"], ["cls", "prov", "region"], ["cls", "region"], ["cls"]]
home_fill = cell_median(v9[903][donor], [d.loc[donor, L] for L in lev], [d[L] for L in lev])
d["home_fill_rs"] = np.where(need, home_fill, 0)
NOTE["homes_filled"] = int(need.sum())

# ----------------------------------------------------------------------------------------------- Section 10B: animals
l10 = read("sec_10b_livestock.dta", ["hhcode", "code", "s10c1"])
items = l10[l10.code.between(151, 160)].groupby("hhcode").s10c1.apply(lambda s: pos(s).sum())
total = l10[l10.code == 165].groupby("hhcode").s10c1.apply(lambda s: pos(s).sum())
animals = items.combine_first(total).reindex(d.index).fillna(0)

# ----------------------------------------------------------------------------------------------- Section 7: durables at resale prices
s7 = read("sec_7.dta", ["hhcode", "itc", "s7m_a", "s7m_b", "s7m_c"])
s7 = s7[s7.itc.between(701, 735)].copy()
sold = s7[s7.s7m_c > 0].copy()
sold["n_sold"] = (sold.s7m_a.fillna(0) - sold.s7m_b.fillna(0)).clip(lower=1)
sold["unit"] = sold.s7m_c / sold.n_sold
LABELS = {701: "Radio", 702: "Television", 703: "LCD/LED", 704: "Refrigerator", 705: "Freezer", 706: "Washing machine",
          707: "Dryer", 708: "Air conditioner", 709: "Air cooler", 710: "Fan", 711: "Stove", 712: "Cooking range",
          713: "Microwave", 714: "Sewing machine", 715: "Knitting machine", 716: "Iron", 717: "Water filter",
          718: "Donkey pump", 719: "Turbine", 720: "Chair", 721: "Table", 722: "UPS", 723: "Generator",
          724: "Solar panel", 725: "Heater", 726: "Geyser", 727: "Bicycle", 728: "Motorcycle", 729: "Scooter",
          730: "Car", 731: "Van/truck/bus", 732: "Motor boat", 733: "Tractor/trolley", 734: "Watch", 735: "Animal cart"}
BORROW = {729: 728, 715: 714, 732: 731}       # fewer than 10 sales: priced as a similar item
g = sold.groupby("itc").unit
PRICES = pd.DataFrame({"item": pd.Series(LABELS), "n_sales": g.size(), "median_resale_rs": g.median()})
PRICES.index.name = "itc"
PRICES["n_sales"] = PRICES.n_sales.fillna(0).astype(int)
PRICES["price_used_rs"] = PRICES.median_resale_rs
PRICES["price_source"] = "own sales"
for a, b in BORROW.items():
    PRICES.loc[a, ["price_used_rs", "price_source"]] = [PRICES.loc[b, "median_resale_rs"], f"as {LABELS[b].lower()}"]
assert PRICES.price_used_rs.notna().all()
s7["value"] = pos(s7.s7m_b) * s7.itc.map(PRICES.price_used_rs)
durables = s7.groupby("hhcode").value.sum().reindex(d.index).fillna(0)
units_owned = (pos(s7.s7m_b) * d.weight.reindex(s7.hhcode).fillna(0).to_numpy()).groupby(s7.itc).sum()
PRICES["units_owned_m"] = units_owned / 1e6
PRICES["price_used_usd"] = PRICES.price_used_rs / RS_PER_USD23
PRICES["share_of_durable_value_%"] = PRICES.price_used_rs * units_owned / (PRICES.price_used_rs * units_owned).sum() * 100

# ----------------------------------------------------------------------------------------------- Section 9B: savings, jewellery, loans
f9 = read("sec_9b.dta")
f9v = f9[f9.code.isin([951, 955, 958, 963])].pivot_table(index="hhcode", columns="code", values="c02",
                                                         aggfunc="sum").reindex(d.index).fillna(0).clip(lower=0)
NOTE["jewellery_fixed"] = int((f9v[955] == 440_000_308).sum())
f9v.loc[f9v[955] == 440_000_308, 955] = 440_000

# ----------------------------------------------------------------------------------------------- one row per household
d["A1_rep_rs"] = v9[901]
d["A1_rs"] = v9[901] + d.land_fill_rs
d["A2_rep_rs"] = v9[903]
d["A2_rs"] = v9[903] + d.home_fill_rs
d["A3_rs"] = d["A3_rep_rs"] = v9[902] + v9[904]
d["A4_rs"] = d["A4_rep_rs"] = animals
d["A5_rs"] = d["A5_rep_rs"] = durables
d["A6_rs"] = d["A6_rep_rs"] = f9v[951] + f9v[955] + f9v[958]
d["total_rs"] = d[[f"{a}_rs" for a in ASSETS]].sum(axis=1)
d["total_rep_rs"] = d[[f"{a}_rep_rs" for a in ASSETS]].sum(axis=1)
d["loans_rs"] = f9v[963]
d["savings_rs"], d["jewellery_rs"], d["securities_rs"] = f9v[951], f9v[955], f9v[958]
W = d.weight
NOTE["fill_share_of_assets_%"] = float(((d.land_fill_rs + d.home_fill_rs) * W).sum() / (d.total_rs * W).sum() * 100)
NOTE["land_fill_share_of_A1_%"] = float((d.land_fill_rs * W).sum() / (d.A1_rs * W).sum() * 100)
NOTE["home_fill_share_of_A2_%"] = float((d.home_fill_rs * W).sum() / (d.A2_rs * W).sum() * 100)
