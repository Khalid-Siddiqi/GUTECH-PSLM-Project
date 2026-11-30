"""Shared data for Experiment 5: households, areas, classes, the 16 Section 6F items, and the design-based estimator.

Imported by food_items_by_area.py (tables and area charts) and build_food_infographics.py (infographic and heatmaps),
so both use exactly the same households, item definitions and recall factors.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parent
RAW = ROOT / "HIES 2024_2025" / "Stata data"
sys.path.insert(0, str(ROOT / "hiespk" / "src"))
from hiespk import load_parameters, load_round                      # noqa: E402
from hiespk.specs import per_month, recall_rule                     # noqa: E402

TAB, FIG = HERE / "tables", HERE / "charts"
TAB.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
_round = load_round("hies_2024_25")
RECALL = _round["modules"]["consumption"]["recall"]

# ----------------------------------------------------------------------------------------------- households and areas
d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False,
                usecols=["hhcode", "prcode", "region", "weight", "hhsize", "exp_food", "exp_restaurants_hotels", "exp_per_person"])
d["food_pbs"] = d.exp_food + d.exp_restaurants_hotels          # PBS's "food" includes hotels and restaurants

# classes ($3 / $6 / $10 / $20 per person per day, 2023 PPP; PPP rate from hiespk)
par = load_parameters()
cpi = par[par.parameter == "cpi"].set_index("year").value
ppp23 = par[(par.parameter == "ppp_private_consumption") & (par.year == 2023)].value.item()
RS_PER_USD23 = ppp23 * (cpi[2024] + cpi[2025]) / 2 / cpi[2023]
CUTS = np.array([3, 6, 10, 20]) * 365 / 12 * RS_PER_USD23
d["cls"] = np.searchsorted(CUTS, d.exp_per_person, side="right") + 1
CLASS_NAMES = ["Lower", "Lower-middle", "Middle", "Upper-middle", "Upper"]
CLASS_RANGES = ["< $3", "$3–6", "$6–10", "$10–20", "> $20"]

d["division"] = d.prcode // 1_000_000
MEGA = {35, 25}                                                 # Karachi, Lahore divisions
LARGE = {23, 21, 24, 14, 27, 33, 61, 41}                        # Faisalabad, Rawalpindi, Gujranwala, Peshawar, Multan, Hyderabad, Islamabad, Quetta
CITY_DIVISIONS = {35: "Karachi", 25: "Lahore", 23: "Faisalabad", 21: "Rawalpindi", 24: "Gujranwala", 14: "Peshawar",
                  27: "Multan", 33: "Hyderabad", 61: "Islamabad", 41: "Quetta"}     # Pakistan's 10 largest cities (Census 2023)
AREAS = ["Rural", "Smaller cities & towns", "Large cities", "Karachi & Lahore"]
d["area"] = np.select([d.region == "rural", d.division.isin(MEGA), d.division.isin(LARGE)],
                      ["Rural", "Karachi & Lahore", "Large cities"], "Smaller cities & towns")
d["city"] = np.where(d.region == "urban", d.division.map(CITY_DIVISIONS).fillna("Other towns"), "")
GROUPS = {a: (d.area == a).to_numpy() for a in AREAS} | {"Urban (all)": (d.region == "urban").to_numpy(),
                                                       "Pakistan": np.ones(len(d), bool)}

# ----------------------------------------------------------------------------------------------- items
# name: (item codes, unit of the quantity or None when units are mixed and only rupees are meaningful)
rng = lambda a, b: list(range(a, b + 1))
ITEMS = {
    "Wheat & flour":          (rng(11101, 11102), "kg"),
    "Rice":                   ([11103], "kg"),
    "Pulses":                 (rng(11110, 11115), "kg"),       # as PBS Table 3.7.C: without whole gram (11109)
    "Milk, fresh":            ([11401], "litres"),
    "Milk, packaged":         ([11403], "litres"),
    "Vegetable ghee":         ([11503], "kg"),
    "Cooking oil":            ([11504, 11505], "litres"),
    "Sugar":                  ([11801], "kg"),                 # as PBS Table 3.7.C: desi and milled, without gur
    "Tea":                    ([12101], "grams"),
    "Meat (beef, mutton, chicken)": (rng(11201, 11204), "kg"),
    "Eggs":                   ([11409], "number"),
    "Fresh fruit":            (rng(11601, 11611), None),
    "Vegetables":             (rng(11701, 11713), None),
    "Cold drinks":            ([12201], "litres"),
    "Bottled water":          ([12205], "litres"),
    "Eating out & takeaway":  (rng(110001, 110020), None),
}
codes = sorted({c for cs, _ in ITEMS.values() for c in cs})
raw = pd.read_stata(RAW / "sec_6a_consum_exp.dta", convert_categoricals=False,
                    columns=["hhcode", "itc", "q1", "v1", "q2", "v2", "q3", "v3", "q4", "v4"])
raw = raw[raw.itc.isin(codes)].copy()
raw["hhcode"] = raw.hhcode.round().astype("int64")
factor = {c: per_month(recall_rule(c, RECALL)) for c in codes}   # 14-day items x 2.17, monthly items x 1
raw["f"] = raw.itc.map(factor)
raw["qty"] = raw[["q1", "q2", "q3", "q4"]].fillna(0).clip(lower=0).sum(axis=1) * raw.f
raw["rs"] = raw[["v1", "v2", "v3", "v4"]].fillna(0).clip(lower=0).sum(axis=1) * raw.f
item_of = {c: name for name, (cs, _) in ITEMS.items() for c in cs}
raw["item"] = raw.itc.map(item_of)
qty = raw.pivot_table(index="hhcode", columns="item", values="qty", aggfunc="sum").reindex(d.hhcode).fillna(0)
rs = raw.pivot_table(index="hhcode", columns="item", values="rs", aggfunc="sum").reindex(d.hhcode).fillna(0)
RECALL_OF = {name: ("14 days" if factor[cs[0]] > 1 else "1 month") for name, (cs, _) in ITEMS.items()}

# ----------------------------------------------------------------------------------------------- design-based estimates
STRATA, PSU, W = (d.prcode // 100_000).to_numpy(), d.prcode.to_numpy(), d.weight.to_numpy()
hhsize = d.hhsize.to_numpy()


def est(y, mask, ratio_den=None):
    """Weighted mean of y over households in mask (or ratio of totals y / ratio_den), with a 95% CI (Taylor linearisation)."""
    y = np.asarray(y, float)
    den = np.ones(len(y)) if ratio_den is None else np.asarray(ratio_den, float)
    wd = W * mask
    R = (wd * y).sum() / (wd * den).sum()
    z = wd * (y - R * den) / (wd * den).sum()
    t = pd.DataFrame({"h": STRATA, "j": PSU, "z": z}).groupby(["h", "j"]).z.sum()
    g = t.groupby(level=0)
    n_h = g.transform("size")
    se = np.sqrt((n_h / (n_h - 1) * (t - g.transform("mean")) ** 2)[n_h > 1].sum())
    return R, R - 1.96 * se, R + 1.96 * se
