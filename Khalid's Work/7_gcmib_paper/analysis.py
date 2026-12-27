"""
Experiment 7: analysis behind the GCMIB 2027 conference paper
"Consumer segmentation of Pakistani households using World Bank poverty lines and machine learning" (HIES 2024-25).

Run from this folder:  python analysis.py   (about 2-3 minutes)

Inputs  : ../0_household_master/outputs/household_master.csv, ../1_social_classes/outputs/household_classes.csv,
          ../6_household_assets/tables/household_assets.csv, ../../HIES 2024_2025/Stata data/sec_05m1_housingchar.dta
Outputs : figures/*.pdf (+ .png), tables/*.csv, paper/numbers.tex and paper/tab_*.tex (read by paper/Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.tex)

Unit of analysis: the household. Every share is % of households, weighted by the household weight.
Population (weight x household size) is used only where a figure says "people".

Money: 2023 PPP dollars, $1 = Rs 67.96 in 2024-25 prices (same constants as ../reports/build_reports.py).

Classes: the World Bank's lines (June 2025 update, 2021 PPP): $3.00 extreme poverty, $4.20 lower-middle-income
poverty line, $8.30 upper-middle-income poverty line, $28 prosperity standard. They are expressed in 2023 PPP dollars
by US CPI inflation 2021 -> 2023, so they keep their real value: $3.37 / $4.72 / $9.33 / $31.49.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss, cohen_kappa_score, f1_score,
                             roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
DATA = WORK.parent / "HIES 2024_2025" / "Stata data"
FIG, TAB, TEX = HERE / "figures", HERE / "tables", HERE / "paper"
for p in (FIG, TAB, TEX):
    p.mkdir(exist_ok=True)

# ------------------------------------------------------------------ money (copied from ../reports/build_reports.py)
PPP_2023 = 59.2849                      # World Bank WDI PA.NUS.PRVT.PP, Pakistan 2023
CPI_2023 = 343.42108                    # World Bank WDI FP.CPI.TOTL, Pakistan (2010 = 100)
CPI_HIES = (386.80386 + 400.51819) / 2  # fieldwork Oct 2024 - Jun 2025
RS = PPP_2023 * CPI_HIES / CPI_2023     # Rs per 2023 PPP $ in 2024-25 prices (about 67.96)
DAYS = 365 / 12
# robustness only: the World Bank's own route, survey rupees -> 2021 PPP $ (WDI PA.NUS.PRVT.PP 2021, FP.CPI.TOTL 2021)
PPP_2021, CPI_2021 = 42.5276718, 219.0789001
RS21 = PPP_2021 * CPI_HIES / CPI_2021   # Rs per 2021 PPP $ in 2024-25 prices (about 76.4)
FX = (278.580716 + 281.143001) / 2      # market exchange rate, Rs per US$, 2024-25 (WDI PA.NUS.FCRF)
# World Bank, Pakistan Poverty and Equity Brief, October 2026: % of people below $3.00 / $4.20 / $8.30 (2021 PPP), 2024-25
WB_BRIEF_BELOW = [23.0, 47.9, 87.1]
WB_NATIONAL = 28.9   # same brief: % of people below the national poverty line, 2024-25

# ------------------------------------------------------------------ World Bank class lines
US_CPI_2021, US_CPI_2023 = 270.970, 304.702          # US BLS CPI-U, annual averages
US_21_23 = US_CPI_2023 / US_CPI_2021                  # 2021 $ -> 2023 $ (about 1.1245)
WB_2021 = np.array([3.00, 4.20, 8.30, 28.0])         # $ per person per day, 2021 PPP
LINES = WB_2021 * US_21_23                            # the same lines in 2023 PPP $
NAMES = ["Extreme poor", "Poor", "Vulnerable", "Middle class", "Affluent"]
SHORT = ["Ext.\\ poor", "Poor", "Vuln.", "Middle", "Affl."]
f2 = lambda v: f"{v:.2f}"
RANGES = [f"<{f2(LINES[0])}", f"{f2(LINES[0])}-{f2(LINES[1])}", f"{f2(LINES[1])}-{f2(LINES[2])}",
          f"{f2(LINES[2])}-{f2(LINES[3])}", f">{f2(LINES[3])}"]
K = range(1, 6)

# ------------------------------------------------------------------ data
d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False)
h5 = (pd.read_stata(DATA / "sec_05m1_housingchar.dta", convert_categoricals=False,
                    columns=["hhcode", "s5m1q10", "s5m1q111a", "s5m1q115a", "s5m1q116a"])
      .set_index("hhcode").reindex(d.hhcode))
W = d.weight.to_numpy()
N_HH, N_POP = W.sum(), d.pop_weight.sum()
d["usd_day"] = d.exp_per_person / DAYS / RS
pp = d.usd_day.to_numpy()
d["cls"] = np.searchsorted(LINES, pp, side="right") + 1
CLS = d.cls.to_numpy()
MCP = CLS >= 4          # middle class and affluent ("MC+")
ABOVE = CLS >= 3        # above the World Bank poverty line for lower-middle-income countries
URB = (d.region == "urban").to_numpy()


def share(mask, within=None):
    """% of households (weighted) with mask, among households in `within`."""
    within = np.ones(len(d), bool) if within is None else np.asarray(within)
    mask = np.asarray(mask)
    return W[mask & within].sum() / W[within].sum() * 100


def se_share(mask, within=None):
    """Design-based (Taylor-linearised) standard error of share(), strata and PSUs, in % points."""
    within = np.ones(len(d), bool) if within is None else np.asarray(within)
    y, w = np.asarray(mask, float)[within], W[within]
    p = (w * y).sum() / w.sum()
    z = pd.DataFrame({"h": d.stratum[within].to_numpy(), "c": d.prcode[within].to_numpy(),
                      "z": w * (y - p) / w.sum()}).groupby(["h", "c"]).z.sum().reset_index()
    g = z.groupby("h").z
    n, dev = g.transform("size"), z.z - g.transform("mean")
    return np.sqrt((n / (n - 1).clip(lower=1) * dev ** 2)[n > 1].sum()) * 100


def pop_share(mask):
    return d.pop_weight[np.asarray(mask)].sum() / N_POP * 100


def wmedian(x, w):
    o = np.argsort(x); cw = np.cumsum(w[o]); return x[o][np.searchsorted(cw, cw[-1] / 2)]


num = {}   # name -> formatted string, written to paper/numbers.tex


def put(name, value, fmt="{:.1f}"):
    num[name] = value if isinstance(value, str) else fmt.format(value)


put("rate", RS, "{:.2f}"); put("usInfl", US_21_23, "{:.4f}")
put("wbBelowNat", WB_NATIONAL)
put("rateTwentyOne", RS21, "{:.2f}"); put("fx", FX, "{:.0f}"); put("fxRatio", FX / RS, "{:.1f}")
put("lineRsA", WB_2021[0] * RS21, "{:.0f}"); put("lineRsAours", LINES[0] * RS, "{:.0f}")
put("rsGap", abs(RS21 * WB_2021[0] / (RS * LINES[0]) - 1) * 100, "{:.1f}")
put("nsample", len(d), "{:,}"); put("hhM", N_HH / 1e6); put("popM", N_POP / 1e6)
put("hhsize", np.average(d.hhsize, weights=W), "{:.2f}")
for i, kk in enumerate(["A", "B", "C", "D"]):
    put(f"line{kk}", LINES[i], "{:.2f}"); put(f"wb{kk}", WB_2021[i], "{:.2f}")

# ================================================================== 1. the five segments
rows = []
for k in K:
    s = CLS == k
    rows.append(dict(cls=NAMES[k - 1], range=RANGES[k - 1], hh_m=W[s].sum() / 1e6, pct_hh=share(s), se_hh=se_share(s),
                     pct_pop=pop_share(s), hhsize=np.average(d.hhsize[s], weights=W[s]),
                     pcc=(W[s] * d.exp_total[s]).sum() / d.pop_weight[s].sum() / DAYS / RS,
                     cons_bn=(W[s] * d.exp_total[s]).sum() * 12 / RS / 1e9, pct_urban=share(URB, s), n=int(s.sum())))
seg = pd.DataFrame(rows)
seg["pct_cons"] = seg.cons_bn / seg.cons_bn.sum() * 100
seg.to_csv(TAB / "segments.csv", index=False)
print(seg.round(2).to_string())
for k in K:
    put(f"hh{k}", seg.pct_hh[k - 1]); put(f"hhM{k}", seg.hh_m[k - 1]); put(f"cons{k}", seg.pct_cons[k - 1])
    put(f"pop{k}", seg.pct_pop[k - 1]); put(f"pcc{k}", seg.pcc[k - 1], "{:.2f}"); put(f"urb{k}", seg.pct_urban[k - 1])
    put(f"size{k}", seg.hhsize[k - 1]); put(f"consBn{k}", seg.cons_bn[k - 1], "{:.0f}"); put(f"se{k}", seg.se_hh[k - 1], "{:.2f}")
for lab, m, lo in [("mcp", MCP, 3), ("above", ABOVE, 2)]:
    put(f"{lab}HH", share(m)); put(f"{lab}HHM", W[m].sum() / 1e6); put(f"{lab}Pop", pop_share(m))
    put(f"{lab}PopM", d.pop_weight[m].sum() / 1e6); put(f"{lab}Cons", seg.pct_cons[lo:].sum())
    put(f"{lab}ConsBn", seg.cons_bn[lo:].sum(), "{:.0f}")
    put(f"{lab}Lo", share(m) - 1.96 * se_share(m)); put(f"{lab}Hi", share(m) + 1.96 * se_share(m))
    put(f"{lab}Urban", share(m, URB)); put(f"{lab}Rural", share(m, ~URB))
    put(f"{lab}RuralShare", W[m & ~URB].sum() / W[m].sum() * 100)
put("totConsBn", seg.cons_bn.sum(), "{:.0f}")
put("belowHH", share(CLS <= 2)); put("belowPop", pop_share(CLS <= 2)); put("belowHHM", W[CLS <= 2].sum() / 1e6)
PROV = {"punjab": "Punjab", "sindh": "Sindh", "kp": "Khyber Pakhtunkhwa", "balochistan": "Balochistan", "islamabad": "Islamabad"}
for pv in PROV:
    put(f"mcp{pv}", share(MCP, d.province == pv)); put(f"above{pv}", share(ABOVE, d.province == pv))
# Table: segments by area and province, with design-based SEs and sample sizes
tex = [r"\begin{tabular}{@{}lrrr@{}}", r"\toprule",
       r"Area & $n$ & \% vulnerable+ (SE) & \% middle class+ (SE) \\", r"\midrule"]
for lab, msk in [("Urban", URB), ("Rural", ~URB)] + [(nm, (d.province == pv).to_numpy()) for pv, nm in PROV.items()]:
    tex.append(f"{lab} & {int(msk.sum()):,} & {share(ABOVE, msk):.1f} ({se_share(ABOVE, msk):.1f}) & "
               f"{share(MCP, msk):.1f} ({se_share(MCP, msk):.1f}) \\\\")
    if lab == "Rural":
        tex.append(r"\midrule")
tex += [f"Pakistan & {len(d):,} & {share(ABOVE):.1f} ({se_share(ABOVE):.1f}) & {share(MCP):.1f} ({se_share(MCP):.1f}) \\\\",
        r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_area.tex").write_text("\n".join(tex), encoding="utf-8")
put("nIslamabad", f"{int((d.province == 'islamabad').sum()):,}")

# flexible budget, $ per household per month: consumption minus food, housing and utilities (incl. imputed rent),
# education, health and transport. Furnishings and appliances is the part actually spent on household goods.
FLEX = (d.exp_total - d.exp_food - d.exp_housing_utilities - d.exp_education - d.exp_health
        - d.exp_transport).to_numpy() / RS
FURN = d.exp_furnishings.to_numpy() / RS
# narrower version (an upper bound is FLEX): also excludes clothing and personal care, which are largely necessities
NARROW = FLEX - (d.exp_clothing + d.exp_personal_care_misc).to_numpy() / RS
avg = lambda x, m: np.average(x[m], weights=W[m])
tex = [r"\begin{tabular}{@{}lrrrrrrrrrr@{}}", r"\toprule",
       r"Segment & $n$ & HH (m) & \% HH (SE) & \% people & Size & \$/day & \% cons. & Flexible & Narrow & Furn. \\",
       r"\midrule"]
for k, (_, r) in zip(K, seg.iterrows()):
    s = CLS == k
    tex.append(f"{r.cls} & {r.n:,} & {r.hh_m:.1f} & {r.pct_hh:.1f} ({r.se_hh:.1f}) & {r.pct_pop:.1f} & {r.hhsize:.1f} & "
               f"{r.pcc:.2f} & {r.pct_cons:.1f} & {avg(FLEX, s):,.0f} & {avg(NARROW, s):,.0f} & {avg(FURN, s):,.0f} \\\\")
    put(f"flex{k}", avg(FLEX, s), "{:,.0f}"); put(f"flexFx{k}", avg(FLEX, s) * RS / FX, "{:.0f}")
    put(f"narrow{k}", avg(NARROW, s), "{:,.0f}"); put(f"narrowFx{k}", avg(NARROW, s) * RS / FX, "{:.0f}")
    put(f"furn{k}D", avg(FURN, s), "{:,.0f}"); put(f"furnFx{k}", avg(FURN, s) * RS / FX, "{:.0f}")
tex += [r"\midrule"]
for lab, m, lo in [("Vulnerable and above", ABOVE, 2), ("Middle class and above", MCP, 3)]:
    tex.append(f"{lab} & {int(m.sum()):,} & {W[m].sum() / 1e6:.1f} & {share(m):.1f} ({se_share(m):.1f}) & {pop_share(m):.1f} & "
               f"{np.average(d.hhsize[m], weights=W[m]):.1f} & "
               f"{(W[m] * d.exp_total[m]).sum() / d.pop_weight[m].sum() / DAYS / RS:.2f} & {seg.pct_cons[lo:].sum():.1f} & "
               f"{avg(FLEX, m):,.0f} & {avg(NARROW, m):,.0f} & {avg(FURN, m):,.0f} \\\\")
allm = np.ones(len(d), bool)
tex += [f"All households & {len(d):,} & {N_HH / 1e6:.1f} & 100.0 & 100.0 & {np.average(d.hhsize, weights=W):.1f} & "
        f"{(W * d.exp_total).sum() / N_POP / DAYS / RS:.2f} & 100.0 & {avg(FLEX, allm):,.0f} & {avg(NARROW, allm):,.0f} & {avg(FURN, allm):,.0f} \\\\",
        r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_segments.tex").write_text("\n".join(tex), encoding="utf-8")

# ================================================================== 2. thresholds: World Bank lines, PPP sensitivity, K-means, Ghani
grid = np.round(np.arange(1, 40.01, 0.25), 2)
sens = pd.DataFrame({"line": grid, "pct_hh": [W[pp >= L].sum() / N_HH * 100 for L in grid],
                     "pct_pop": [d.pop_weight[pp >= L].sum() / N_POP * 100 for L in grid]})
sens.to_csv(TAB / "sensitivity_line.csv", index=False)
# K-means thresholds of Experiment 1 (data-driven, 5 clusters on log consumption per person)
km = d[["hhcode"]].merge(pd.read_csv(WORK / "1_social_classes/outputs/household_classes.csv",
                                     usecols=["hhcode", "class_A"]), on="hhcode", how="left").class_A.to_numpy()
KM_CUTS = np.array([np.sqrt(d.exp_per_person[km == k].max() * d.exp_per_person[km == k + 1].min())
                    for k in range(1, 5)]) / DAYS / RS
# ---- the consumption aggregate (Section 6A), rebuilt item by item with the rules of ../0_household_master:
# value = bought (v1) + wages in kind (v2) + own production (v3) + gifts (v4); page-total rows (itc < 10000) dropped;
# monthly = 14-day items x 365/12/14, monthly items x 1, 12-month items x 1/12.
def part_of(code):
    """Recall period of a Section 6A item: A = 14 days; B, C = one month; D = 12 months; E = 12 months, durables."""
    group = code // 100
    if group in (112, 113, 114, 116, 117, 122) or 11801 <= code <= 11810 or 11901 <= code <= 11908:
        return "A"
    if group in (111, 115, 121, 561, 1211, 1212, 1213) or 11909 <= code <= 11912 or 110000 <= code < 111000:
        return "B"
    if code // 1000 in (22, 45) or group in (441, 442):
        return "C"
    if (code // 1000 == 51 or group in (522, 911) or 53103 <= code <= 53107 or 54104 <= code <= 54107
            or code in (55101, 55201, 71101, 82101, 123102, 123103)):
        return "E"
    return "D"


PER_MONTH = {"A": 365 / 12 / 14, "B": 1, "C": 1, "D": 1 / 12, "E": 1 / 12}
r6 = pd.read_stata(DATA / "sec_6a_consum_exp.dta", convert_categoricals=False, columns=["hhcode", "itc", "v1", "v2", "v3", "v4"])
r6 = r6[r6.itc >= 10000].copy()
r6["value"] = r6[["v1", "v2", "v3", "v4"]].fillna(0).sum(axis=1)
r6 = r6[r6.value > 0].copy()
r6["hhcode"] = r6.hhcode.round().astype("int64")
r6["part"] = r6.itc.map({c: part_of(c) for c in r6.itc.unique()})
r6["monthly"] = r6.value * r6.part.map(PER_MONTH)
HHI = d.hhcode.round().astype("int64")
by_hh6 = lambda m: r6[m].groupby("hhcode").monthly.sum().reindex(HHI).fillna(0).to_numpy()
tot6 = by_hh6(np.ones(len(r6), bool))
print(f"check: rebuilt Section 6A total vs exp_total, max abs diff Rs {np.abs(tot6 - d.exp_total.to_numpy()).max():.2f}")
DURP = by_hh6(r6.part == "E")                                    # durable purchases (furniture, appliances, vehicles ...)
CEREM = by_hh6(r6.itc.isin([127003, 127004, 127005]))           # food at religious occasions, marriage halls, qurbani
put("nItems", str(r6.itc.nunique())); put("nDurItems", str(r6[r6.part == "E"].itc.nunique()))
put("nItemsA", str(r6[r6.part == "A"].itc.nunique()))
put("durPurchShare", (W * DURP).sum() / (W * d.exp_total).sum() * 100)
put("healthShare", (W * d.exp_health).sum() / (W * d.exp_total).sum() * 100)
put("ceremShare", (W * CEREM).sum() / (W * d.exp_total).sum() * 100)
# fieldwork-weighted CPI: the 2024 and 2025 annual CPIs weighted by the share of households interviewed in each year
iyear = pd.to_datetime(d.interview_date, errors="coerce").dt.year
print("interview years:", iyear.value_counts(dropna=False).to_dict())
W24 = W[(iyear == 2024).to_numpy()].sum() / W[iyear.notna().to_numpy()].sum()
CPI_FW = W24 * 386.80386 + (1 - W24) * 400.51819
RS_FW = PPP_2023 * CPI_FW / CPI_2023
put("fwTwentyFour", W24 * 100, "{:.0f}"); put("cpiFw", CPI_FW, "{:.1f}"); put("rateFw", RS_FW, "{:.2f}")
ppd = lambda tot, rs=RS: (tot / d.hhsize.to_numpy()) / DAYS / rs
ALT = {"NoDur": ppd(d.exp_total.to_numpy() - DURP),
       "NoDhc": ppd(d.exp_total.to_numpy() - DURP - d.exp_health.to_numpy() - CEREM),
       "Fw": ppd(d.exp_total.to_numpy(), RS_FW),
       "All": ppd(d.exp_total.to_numpy() - DURP - d.exp_health.to_numpy() - CEREM, RS_FW)}
for lab, v in ALT.items():
    put(f"above{lab}", share(v >= LINES[1])); put(f"mcp{lab}", share(v >= LINES[2]))
    g_ = [pop_share(v >= LINES[i]) - (100 - WB_BRIEF_BELOW[i]) for i in range(3)]
    put(f"wbGap{lab}Min", min(g_)); put(f"wbGap{lab}Max", max(g_))
    put(f"wbUnder{lab}Lo", -max(g_)); put(f"wbUnder{lab}Hi", -min(g_))     # gap below the World Bank, as positive points
    put(f"wbRelGap{lab}", (pop_share(v >= LINES[2]) / (100 - WB_BRIEF_BELOW[2]) - 1) * 100, "{:.0f}")

# Table 2: households at or above each World Bank line (the only class lines used in the paper)
WB_NAMES = ["Extreme poverty", "LMIC poverty", "UMIC poverty", "Prosperity"]
tex = [r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
       r"& \multicolumn{2}{c}{\$/day} & & & \multicolumn{3}{c}{\% people} \\", r"\cmidrule(lr){2-3}\cmidrule(l){6-8}",
       r"World Bank line & 2021 & 2023 & \% HH & HH (m) & Study & Alt. & WB \\", r"\midrule"]
for i, (nm, L21, L23) in enumerate(zip(WB_NAMES, WB_2021, LINES)):
    at = pp >= L23
    wb = f"{100 - WB_BRIEF_BELOW[i]:.1f}" if i < 3 else "--"
    tex.append(f"{nm} & {L21:.2f} & {L23:.2f} & {share(at):.1f} & {W[at].sum() / 1e6:.1f} & {pop_share(at):.1f} & "
               f"{pop_share(ALT['All'] >= L23):.1f} & {wb} \\\\")
    if i < 3:
        put(f"pplBelow{'ABC'[i]}", 100 - pop_share(at)); put(f"wbBelow{'ABC'[i]}", WB_BRIEF_BELOW[i])
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_sensitivity.tex").write_text("\n".join(tex), encoding="utf-8")
gaps = [pop_share(pp >= LINES[i]) - (100 - WB_BRIEF_BELOW[i]) for i in range(3)]
put("wbGapMin", min(gaps)); put("wbGapMax", max(gaps))
# robustness: the World Bank's own conversion route (survey Rs -> 2021 PPP $ by Pakistan CPI, lines unchanged)
pp21 = (d.exp_per_person / DAYS / RS21).to_numpy()
put("aboveHH21", share(pp21 >= WB_2021[1])); put("mcpHH21", share(pp21 >= WB_2021[2]))
# robustness: consumption without imputed rent
pp_norent = ((d.exp_total - d.exp_imputed_rent) / d.hhsize / DAYS / RS).to_numpy()
put("aboveNoRent", share(pp_norent >= LINES[1])); put("mcpNoRent", share(pp_norent >= LINES[2]))
# robustness: square-root equivalence scale, lines scaled to the average household (so the national mean is unchanged)
eq = (d.exp_total / np.sqrt(d.hhsize)).to_numpy() / DAYS / RS
ref = np.sqrt(np.average(d.hhsize, weights=W))          # an average household of size s: per person = eq / sqrt(s)
put("aboveSqrt", share(eq / ref >= LINES[1])); put("mcpSqrt", share(eq / ref >= LINES[2]))
# the exact conversion inputs, reported in the paper
put("pppTT", PPP_2023, "{:.2f}"); put("pppTO", PPP_2021, "{:.2f}")
put("cpiTT", CPI_2023, "{:.1f}"); put("cpiTO", CPI_2021, "{:.1f}"); put("cpiHies", CPI_HIES, "{:.1f}")
put("cpiTwentyFour", 386.80386, "{:.1f}"); put("cpiTwentyFive", 400.51819, "{:.1f}")
put("pppRatio", PPP_2023 / PPP_2021, "{:.3f}"); put("pakInfl", CPI_2023 / CPI_2021, "{:.3f}")
put("impliedRel", (PPP_2023 / PPP_2021) / (CPI_2023 / CPI_2021), "{:.3f}")   # = 1 / (implied US deflator ratio)
# robustness: spatial and temporal food price index from unit values (Section 6A purchases, quantity q1, value v1)
# Cells are province x urban/rural x quarter. For each food item, the cell's median unit value is divided by the
# national median; the cell index is the geometric mean of these relatives, weighted by national item food shares.
# Food consumption is divided by the index; non-food is left unchanged (no prices are recorded for it).
s6 = pd.read_stata(DATA / "sec_6a_consum_exp.dta", convert_categoricals=False, columns=["hhcode", "itc", "q1", "v1"])
s6 = s6[(s6.itc >= 10000) & (s6.itc < 20000) & (s6.q1 > 0) & (s6.v1 > 0)].copy()
s6["hhcode"] = s6.hhcode.round().astype("int64")
cellmap = pd.Series((d.province + "_" + d.region + "_" + d.quarter.astype(str)).to_numpy(), index=d.hhcode.astype("int64"))
s6["cell"] = s6.hhcode.map(cellmap); s6["w"] = s6.hhcode.map(pd.Series(W, index=d.hhcode.astype("int64")))
s6 = s6.dropna(subset=["cell"])
s6["uv"] = s6.v1 / s6.q1
nat_med = s6.groupby("itc").uv.median()
cell_n = s6.groupby(["itc", "cell"]).size().unstack()
ok_items = cell_n.index[(cell_n.fillna(0) >= 10).mean(axis=1) >= 0.9]     # items bought in almost every cell
wsh = s6[s6.itc.isin(ok_items)].assign(wv=lambda x: x.w * x.v1).groupby("itc").wv.sum()
wsh = wsh / wsh.sum()
rel = (s6[s6.itc.isin(ok_items)].groupby(["cell", "itc"]).uv.median().unstack() / nat_med[ok_items]).clip(0.33, 3)
logidx = (np.log(rel).fillna(0) * wsh).sum(axis=1) / (rel.notna() * wsh).sum(axis=1)
FPI = np.exp(logidx)
fpi_hh = cellmap.map(FPI).reindex(d.hhcode.astype("int64")).fillna(1).to_numpy()
food_adj = d.exp_food.to_numpy() / fpi_hh
scale = (W * d.exp_food).sum() / (W * food_adj).sum()                     # keep national food consumption unchanged
pp_sp = ((food_adj * scale + d.exp_total - d.exp_food) / d.hhsize / DAYS / RS).to_numpy()
wv = s6.w * s6.v1
put("nFpiItems", str(len(ok_items))); put("fpiShare", wv[s6.itc.isin(ok_items)].sum() / wv.sum() * 100, "{:.0f}")
put("fpiMin", FPI.min(), "{:.2f}"); put("fpiMax", FPI.max(), "{:.2f}")
put("aboveSp", share(pp_sp >= LINES[1])); put("mcpSp", share(pp_sp >= LINES[2]))
for i, kk in enumerate("ABC"):
    put(f"pplAboveSp{kk}", pop_share(pp_sp >= LINES[i]))
gaps_sp = [pop_share(pp_sp >= LINES[i]) - (100 - WB_BRIEF_BELOW[i]) for i in range(3)]
put("wbGapSpMin", min(gaps_sp)); put("wbGapSpMax", max(gaps_sp))
put("wbRelGap", (pop_share(pp >= LINES[2]) / (100 - WB_BRIEF_BELOW[2]) - 1) * 100, "{:.0f}")
FPI.rename("food_price_index").to_csv(TAB / "food_price_index_cells.csv")
print("FPI cells:", FPI.describe().round(3).to_dict(), "items", len(ok_items))
for i in range(4):
    put(f"km{i + 1}", KM_CUTS[i], "{:.2f}")
put("mcpKM", W[pp >= KM_CUTS[2]].sum() / N_HH * 100)
for i, kk in enumerate("ABCD"):
    put(f"kmGap{kk}", abs(KM_CUTS[i] / LINES[i] - 1) * 100)
put("kmAgree", share(np.searchsorted(KM_CUTS, pp, side="right") + 1 == CLS))   # same segment under both cut sets
put("kmKappa", cohen_kappa_score(np.searchsorted(KM_CUTS, pp, side="right") + 1, CLS, sample_weight=W), "{:.2f}")

# ================================================================== 3. imputed (non-cash) consumption
noncash = d.exp_total - d.exp_bought
chk = (d.inkind_wages + d.inkind_own_production + d.inkind_gifts - noncash).abs().max()
print(f"check: non-cash = wages + own production + gifts in kind, max abs diff Rs {chk:.2f}")
put("imputedShare", (W * noncash).sum() / (W * d.exp_total).sum() * 100)
put("imputedRentShare", (W * d.exp_imputed_rent).sum() / (W * d.exp_total).sum() * 100)
cls_cash = np.searchsorted(LINES, (d.exp_bought / d.hhsize / DAYS / RS).to_numpy(), side="right") + 1
imp = pd.DataFrame({"cls": NAMES, "full": [share(CLS == k) for k in K], "cash_only": [share(cls_cash == k) for k in K],
                    "noncash_pct": [(W * noncash)[CLS == k].sum() / (W * d.exp_total)[CLS == k].sum() * 100 for k in K]})
imp.to_csv(TAB / "imputed_consumption.csv", index=False)
print(imp.round(1).to_string())
put("extCash", imp.cash_only[0]); put("belowCash", share(cls_cash <= 2)); put("mcpCash", share(cls_cash >= 4))
put("aboveCash", share(cls_cash >= 3))
put("noncashLow", imp.noncash_pct.min()); put("noncashHigh", imp.noncash_pct.max())
for k in K:
    put(f"noncash{k}", imp.noncash_pct[k - 1])
put("reclassDown", share(cls_cash < CLS))

# ================================================================== 4. budget shares and KNN validation
CATS = {"Food": "exp_food", "Housing \\& utilities": "exp_housing_utilities", "Transport": "exp_transport",
        "Clothing": "exp_clothing", "Health": "exp_health", "Education": "exp_education",
        "Communication": "exp_communication", "Restaurants \\& hotels": "exp_restaurants_hotels",
        "Furnishings \\& appliances": "exp_furnishings", "Recreation": "exp_recreation",
        "Personal care \\& misc.": "exp_personal_care_misc", "Tobacco": "exp_tobacco"}
bs = pd.DataFrame({lab: [(W * d[c])[CLS == k].sum() / (W * d.exp_total)[CLS == k].sum() * 100 for k in K]
                   for lab, c in CATS.items()}, index=NAMES).T
bs.to_csv(TAB / "budget_shares.csv")
show = ["Food", "Housing \\& utilities", "Transport", "Education", "Health", "Restaurants \\& hotels",
        "Furnishings \\& appliances", "Communication"]
tex = [r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule", r"\% of spending & " + " & ".join(SHORT) + r" \\", r"\midrule"]
for lab in show:
    tex.append(f"{lab} & " + " & ".join(f"{v:.1f}" for v in bs.loc[lab]) + r" \\")
    if lab.startswith("Housing"):
        tex.append(r"\quad of which imputed rent & " + " & ".join(
            f"{(W * d.exp_imputed_rent)[CLS == k].sum() / (W * d.exp_total)[CLS == k].sum() * 100:.1f}" for k in K) + r" \\")
tex.append(r"Other categories & " + " & ".join(f"{100 - bs.loc[show, n].sum():.1f}" for n in NAMES) + r" \\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_budget.tex").write_text("\n".join(tex), encoding="utf-8")
for k in K:
    put(f"rent{k}", (W * d.exp_imputed_rent)[CLS == k].sum() / (W * d.exp_total)[CLS == k].sum() * 100)
for lab, kk in [("Food", "food"), ("Education", "edu"), ("Transport", "trans"), ("Restaurants \\& hotels", "rest"),
                ("Housing \\& utilities", "house"), ("Furnishings \\& appliances", "furn"), ("Health", "health")]:
    for k in K:
        put(f"{kk}{k}", bs.loc[lab].iloc[k - 1])

cols = list(CATS.values())


def zscore(X):
    mu = np.average(X, axis=0, weights=W)
    sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=W))
    return ((X - mu) / sd).to_numpy()


PSU = d.prcode.to_numpy()


def class_metrics(yt, pred, wt):
    """Weighted accuracy, Cohen's kappa, macro-F1, % within one segment, recall by segment."""
    return dict(acc=accuracy_score(yt, pred, sample_weight=wt) * 100,
                kappa=cohen_kappa_score(yt, pred, sample_weight=wt),
                f1=f1_score(yt, pred, average="macro", sample_weight=wt),
                within1=wt[np.abs(pred - yt) <= 1].sum() / wt.sum() * 100,
                recall=[wt[(yt == k) & (pred == k)].sum() / wt[yt == k].sum() * 100 for k in K])


# KNN, validated like the other models: the same five PSU folds; within each training fold the features are standardised
# with the training rows only, k is chosen on an inner PSU split (25% of training PSUs), and neighbours vote with their
# household weights.
FOLDS_K = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=7).split(np.zeros(len(d)), CLS, groups=PSU))


def stdz(A, rows):
    mu = np.average(A[rows], axis=0, weights=W[rows])
    sd = np.sqrt(np.average((A[rows] - mu) ** 2, axis=0, weights=W[rows]))
    return (A - mu) / np.where(sd > 0, sd, 1)


def wknn(A, tr, te, k):
    """Weighted KNN vote: standardise on the training rows, sum the household weights of the k nearest neighbours."""
    Z = stdz(A, tr)
    ix = NearestNeighbors(n_neighbors=k).fit(Z[tr]).kneighbors(Z[te], return_distance=False)
    yn, wn = CLS[tr][ix], W[tr][ix]
    return np.column_stack([(wn * (yn == c)).sum(1) for c in K]).argmax(1) + 1


SH = d[cols].div(d.exp_total, axis=0)
KNN_X = {"level": np.log1p(d[cols].div(d.hhsize, axis=0)).to_numpy(),      # what each person spends, by category
         "shares": SH.to_numpy(),                                           # composition only: budget shares
         # compositional version: centred log-ratios, zero shares replaced by half the smallest positive share
         "clr": (lambda S: np.log(S).sub(np.log(S).mean(axis=1), axis=0))(SH.where(SH > 0, SH[SH > 0].min().min() / 2)).to_numpy()}
put("clrZero", (SH.to_numpy() == 0).mean() * 100, "{:.0f}")                # % of household x category cells that are zero
knn_res = {}
for lab, A in KNN_X.items():
    pred, ks = np.zeros(len(d), int), []
    for tr, te in FOLDS_K:
        i_tr, i_va = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=1).split(tr, groups=PSU[tr]))
        a_tr, a_va = tr[i_tr], tr[i_va]
        best = max([5, 15, 25, 51, 101], key=lambda k: accuracy_score(CLS[a_va], wknn(A, a_tr, a_va, k), sample_weight=W[a_va]))
        ks.append(best)
        pred[te] = wknn(A, tr, te, best)
    knn_res[lab] = dict(k=f"{min(ks)}" if min(ks) == max(ks) else f"{min(ks)}--{max(ks)}", **class_metrics(CLS, pred, W))
print("KNN:", knn_res, flush=True)
for lab, kk in [("level", "knn"), ("shares", "knnSh"), ("clr", "knnClr")]:
    r = knn_res[lab]
    put(f"{kk}K", str(r["k"])); put(f"{kk}Acc", r["acc"]); put(f"{kk}Within", r["within1"])
    put(f"{kk}Kappa", r["kappa"], "{:.2f}"); put(f"{kk}Fone", r["f1"], "{:.2f}")
    for k in K:
        put(f"{kk}Rec{k}", r["recall"][k - 1])
put("knnBase", seg.pct_hh.max())                       # always guessing the largest segment
put("knnBaseWithin", seg.pct_hh[1:4].sum())            # ... is within one segment for poor, vulnerable, middle class

# ================================================================== 5. durables, digital and financial access
has = lambda *c: (d[list(c)].fillna(0).sum(axis=1) > 0).to_numpy()
ITEMS = {
    "Mobile phone": d.n_own_mobile.fillna(0).to_numpy() > 0,
    "Smartphone": d.n_own_smartphone.fillna(0).to_numpy() > 0,
    "Internet user": d.n_used_internet.fillna(0).to_numpy() > 0,
    "Bank or mobile-money account": d.n_bank_or_digital_account.fillna(0).to_numpy() > 0,
    "Washing machine": has("own_washing_machine"),
    "Refrigerator": has("own_refrigerator", "own_freezer"),
    "Motorcycle": has("own_motorcycle", "own_scooter"),
    "Television": has("own_television", "own_lcd_led"),
    "Air cooler": has("own_air_cooler"),
    "Solar panel": has("own_solar_panel"),
    "Microwave": has("own_microwave"),
    "Geyser": has("own_geyser"),
    "Laptop or computer": ((h5.s5m1q115a == 1) | (h5.s5m1q116a == 1)).to_numpy(),
    "Air conditioner": has("own_air_conditioner"),
    "Car": has("own_car"),
}
own = pd.DataFrame({lab: [share(m, CLS == k) for k in K] + [share(m), share(m, MCP), share(m, ABOVE)]
                    for lab, m in ITEMS.items()}, index=NAMES + ["All", "MC+", "Vuln+"]).T
own["mcp_without_m"] = [W[MCP & ~m].sum() / 1e6 for m in ITEMS.values()]
own["vuln_without_m"] = [W[(CLS == 3) & ~m].sum() / 1e6 for m in ITEMS.values()]
own["se_all"] = [se_share(m) for m in ITEMS.values()]
own.to_csv(TAB / "ownership_by_segment.csv")
print(own.round(1).to_string())
key = {"Smartphone": "smart", "Washing machine": "wm", "Refrigerator": "fridge", "Motorcycle": "moto",
       "Television": "tv", "Laptop or computer": "pc", "Air conditioner": "ac", "Car": "car",
       "Bank or mobile-money account": "bank", "Internet user": "net", "Solar panel": "solar", "Microwave": "micro",
       "Mobile phone": "mobile", "Air cooler": "cooler", "Geyser": "geyser"}
for lab, kk in key.items():
    for k in K:
        put(f"{kk}{k}", own.loc[lab, NAMES[k - 1]])
    put(f"{kk}All", own.loc[lab, "All"]); put(f"{kk}MCP", own.loc[lab, "MC+"]); put(f"{kk}Above", own.loc[lab, "Vuln+"])
    put(f"{kk}GapMCP", own.loc[lab, "mcp_without_m"]); put(f"{kk}GapVuln", own.loc[lab, "vuln_without_m"])

# income links: remittances from abroad, own non-farm business, BISP
REM = d.tr_remit_abroad.fillna(0).to_numpy() > 0
BIZ = d.n_nonfarm_businesses.fillna(0).to_numpy() > 0
BISP = d.tr_bisp_govt.fillna(0).to_numpy() > 0
for k in K:
    put(f"remit{k}", share(REM, CLS == k)); put(f"biz{k}", share(BIZ, CLS == k)); put(f"bisp{k}", share(BISP, CLS == k))
put("remitMCP", share(REM, MCP)); put("bizMCP", share(BIZ, MCP))
put("remitShareMCP", (W * d.tr_remit_abroad.fillna(0))[MCP].sum() / (W * d.income_full)[MCP].sum() * 100)

# ================================================================== 6. diffusion 2010-11 -> 2024-25 (Ghani 2014, Table 10, All Pakistan)
GHANI = {"Mobile phone": 77.9, "Television": 55.1, "Sewing machine": 52.1, "Washing machine": 43.5,
         "Refrigerator": 37.0, "Motorcycle": 24.1, "Computer": 7.2, "Air cooler": 6.1,
         "Air conditioner": 4.7, "Car": 4.0}
NOW = {"Mobile phone": ITEMS["Mobile phone"], "Television": ITEMS["Television"],
       "Sewing machine": has("own_sewing_machine"), "Washing machine": ITEMS["Washing machine"],
       "Refrigerator": ITEMS["Refrigerator"], "Motorcycle": ITEMS["Motorcycle"],
       "Computer": ITEMS["Laptop or computer"], "Air cooler": ITEMS["Air cooler"],
       "Air conditioner": ITEMS["Air conditioner"], "Car": ITEMS["Car"]}
diff = pd.DataFrame({"y2010": GHANI, "y2024": {k: share(m) for k, m in NOW.items()}})
diff["change_pts"] = diff.y2024 - diff.y2010
diff.to_csv(TAB / "diffusion_2010_2024.csv")
print(diff.round(1).to_string())
for lab, kk in [("Motorcycle", "moto"), ("Refrigerator", "fridge"), ("Washing machine", "wm"), ("Television", "tv"),
                ("Car", "car"), ("Air conditioner", "ac"), ("Computer", "pc"), ("Mobile phone", "mobile"),
                ("Sewing machine", "sew"), ("Air cooler", "cooler")]:
    put(f"{kk}Ten", diff.loc[lab, "y2010"]); put(f"{kk}Now", diff.loc[lab, "y2024"])
    put(f"{kk}Chg", diff.loc[lab, "change_pts"], "{:+.0f}")

# ================================================================== 7. the adoption ladder (Mokken / Loevinger H, weighted)
LADDER = ["Smartphone", "Washing machine", "Refrigerator", "Motorcycle", "Television", "Microwave",
          "Laptop or computer", "Air conditioner", "Car"]
def loevinger(O, w):
    """Weighted Loevinger H for binary items; returns H, item H_i, the item order (most owned first), F and E."""
    p = (w[:, None] * O).sum(0) / w.sum()
    o = np.argsort(-p); O, p = O[:, o], p[o]
    J = O.shape[1]
    F, E = np.zeros((J, J)), np.zeros((J, J))
    for i in range(J):
        for j in range(i + 1, J):                     # item i is more popular ("easier") than item j
            F[i, j] = w[(O[:, j] == 1) & (O[:, i] == 0)].sum() / w.sum()   # Guttman error
            E[i, j] = p[j] * (1 - p[i])                                      # expected errors under independence
    Hi = [1 - (F[i, :].sum() + F[:, i].sum()) / (E[i, :].sum() + E[:, i].sum()) for i in range(J)]
    return 1 - F.sum() / E.sum(), Hi, o, F, E


O = np.column_stack([ITEMS[i] for i in LADDER]).astype(float)
H, Hi, order, F, E = loevinger(O, W)
LADDER, O = [LADDER[i] for i in order], O[:, order]
p = (W[:, None] * O).sum(0) / N_HH
J = len(LADDER)
perfect = np.all(np.diff(O, axis=1) <= 0, axis=1)
trivial = (O.sum(1) == 0) | (O.sum(1) == J)            # owns none or all of the items: cumulative by definition
put("trivial", share(trivial)); put("perfectNontriv", share(perfect & ~trivial, ~trivial))
# standard error of H: bootstrap of PSUs within strata (200 replicates)
rng = np.random.default_rng(3)
psu_rows = pd.Series(np.arange(len(d))).groupby([d.stratum.to_numpy(), PSU]).apply(np.array)
strata = psu_rows.index.get_level_values(0).to_numpy()
Hb = []
for _ in range(200):
    pick = np.concatenate([rng.choice(np.flatnonzero(strata == s), (strata == s).sum()) for s in np.unique(strata)])
    rows = np.concatenate(psu_rows.to_numpy()[pick])
    Hb.append(loevinger(O[rows], W[rows])[0])
put("Hse", np.std(Hb, ddof=1), "{:.3f}")
# invariant item ordering, checked simply: H and the item order in urban and rural areas
for lab, msk in [("Urb", URB), ("Rur", ~URB)]:
    Hs, _, os, _, _ = loevinger(O[msk], W[msk])
    put(f"H{lab}", Hs, "{:.2f}")
    put(f"order{lab}", ", ".join(LADDER[i].lower() for i in os))
from scipy.stats import spearmanr
pu = (W[URB, None] * O[URB]).sum(0); pr = (W[~URB, None] * O[~URB]).sum(0)
put("orderRho", spearmanr(pu, pr)[0], "{:.2f}")
# the scale with the durables left out of the ladder added back
EXTRA = ["Air cooler", "Solar panel", "Geyser"]
Ox = np.column_stack([O] + [ITEMS[i] for i in EXTRA] + [has("own_sewing_machine")]).astype(float)
Hx, Hix, ox, _, _ = loevinger(Ox, W)
namesx = LADDER + EXTRA + ["Sewing machine"]
put("Hext", Hx, "{:.2f}")
for nm, h in zip([namesx[i] for i in ox], Hix):
    if nm in EXTRA + ["Sewing machine"]:
        put("Hi" + nm.replace(" ", ""), h, "{:.2f}")
# within-block scales: the five common goods and the four rare goods separately (a large prevalence gap can inflate H)
put("Hcommon", loevinger(O[:, :5], W)[0], "{:.2f}"); put("Hrare", loevinger(O[:, 5:], W)[0], "{:.2f}")


def aisp(Ox, names, w, c=0.3):
    """Mokken's automated item selection: start with the most scalable pair, add the item that keeps every H_i >= c
    and gives the largest H, repeat; then start a new scale from the items left."""
    left, scales = list(range(Ox.shape[1])), []
    while len(left) >= 2:
        best = None
        for a in left:
            for b in left:
                if a < b:
                    h = loevinger(Ox[:, [a, b]], w)[0]
                    if h >= c and (best is None or h > best[0]):
                        best = (h, [a, b])
        if best is None:
            break
        sc = best[1]
        while True:
            cand = []
            for j in left:
                if j not in sc:
                    h, hi_, _, _, _ = loevinger(Ox[:, sc + [j]], w)
                    if min(hi_) >= c:
                        cand.append((h, j))
            if not cand:
                break
            sc.append(max(cand)[1])
        scales.append(([names[i] for i in sc], loevinger(Ox[:, sc], w)[0]))
        left = [i for i in left if i not in sc]
    return scales


sc = aisp(Ox, namesx, W)
print("AISP scales:", sc)
put("aispOneN", str(len(sc[0][0]))); put("aispOneH", sc[0][1], "{:.2f}")
put("aispOut", ", ".join(n.lower() for n in namesx if n not in sc[0][0]))
lad = pd.DataFrame({"item": LADDER, "own_pct": p * 100, "H_i": Hi})
lad["p_given_prev"] = [np.nan] + [W[(O[:, j] == 1) & (O[:, j - 1] == 1)].sum() / W[O[:, j - 1] == 1].sum() * 100
                                  for j in range(1, J)]
lad.to_csv(TAB / "adoption_ladder.csv", index=False)
keep = [i for i, n in enumerate(LADDER) if n != "Motorcycle"]
H2 = 1 - F[np.ix_(keep, keep)].sum() / E[np.ix_(keep, keep)].sum()
print(lad.round(3).to_string(), f"\nH = {H:.3f}; without motorcycle {H2:.3f}; perfect patterns {share(perfect):.1f}%")
put("H", H, "{:.2f}"); put("Hnomoto", H2, "{:.2f}"); put("perfect", share(perfect))
hi = dict(zip(LADDER, Hi))
put("HiMoto", hi["Motorcycle"], "{:.2f}")
put("HiMin", min(v for n, v in hi.items() if n != "Motorcycle"), "{:.2f}"); put("HiMax", max(Hi), "{:.2f}")
rung = O.sum(1)
for k in K:
    put(f"rung{k}", np.average(rung[CLS == k], weights=W[CLS == k]))
tex = [r"\begin{tabular}{@{}rlrrr@{}}", r"\toprule", r"Rank & Item & \% own & $H_i$ & \% own if previous \\", r"\midrule"]
for i, r in lad.iterrows():
    tex.append(f"{i + 1} & {r['item']} & {r.own_pct:.1f} & {r.H_i:.2f} & "
               f"{'--' if np.isnan(r.p_given_prev) else f'{r.p_given_prev:.1f}'} \\\\")
tex += [r"\midrule", f"\\multicolumn{{5}}{{@{{}}l}}{{Scale $H$ = {H:.2f} ({H2:.2f} without motorcycle)}} \\\\",
        r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_ladder.tex").write_text("\n".join(tex), encoding="utf-8")

# ================================================================== 8. identification models and look-alike households
# All models: scikit-learn HistGradientBoostingClassifier (400 trees, learning rate 0.05, 31 leaves, L2 = 1), trained
# with the household weight as sample weight; predictions out-of-fold from 5 folds formed by PSU.
EDU = {"none": 0, "primary (1-5)": 1, "middle (6-8)": 2, "matric (9-10)": 3, "intermediate (11-12)": 4,
       "graduate or higher": 5}
ON_GRID = h5.s5m1q10.isin([1, 2]).to_numpy()            # main lighting source: grid electricity (with or without solar)
put("gridAll", share(ON_GRID))
base = pd.DataFrame({
    "log_usd_day": np.log(d.usd_day), "hhsize": d.hhsize, "urban": URB.astype(int),
    "head_edu": d.head_education.map(EDU), "head_age": d.head_age, "head_female": (d.head_sex == "female").astype(int),
    "n_earners": d.n_earners, "n_age_0_4": d.n_age_0_4, "share_literate": d.share_literate_10plus,
    "max_school": d.max_years_schooling, "remit_abroad": REM.astype(int), "business": BIZ.astype(int),
    "owns_home": (d.owns_residential_property == "yes").astype(int), "owns_land": (d.owns_agri_land == "yes").astype(int),
    "bank_account": ITEMS["Bank or mobile-money account"].astype(int), "internet": ITEMS["Internet user"].astype(int),
    "smartphone": ITEMS["Smartphone"].astype(int), "grid_electricity": ON_GRID.astype(int)})
for pv in ["punjab", "sindh", "kp", "balochistan"]:
    base[f"prov_{pv}"] = (d.province == pv).astype(int)
DUR_FEAT = ["Washing machine", "Refrigerator", "Motorcycle", "Television", "Air cooler", "Solar panel", "Microwave",
            "Geyser", "Laptop or computer", "Air conditioner", "Car"]
TARGETS = ["Refrigerator", "Washing machine", "Air conditioner", "Laptop or computer", "Car"]
HGB = dict(max_iter=400, learning_rate=0.05, max_leaf_nodes=31, l2_regularization=1.0, random_state=0)
dcol = lambda n: "own_" + n.replace(" ", "_").lower()


def folds(y, seed=7):
    return list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed).split(np.zeros(len(y)), y, groups=PSU))


FOLDS = folds(CLS)


def oof_proba(X, y, fl=None):
    """Out-of-fold probabilities from gradient boosting, folds formed by PSU."""
    fl = folds(y) if fl is None else fl
    binary = y.max() == 1
    out = np.zeros(len(d)) if binary else np.zeros((len(d), int(y.max()) + 1))
    for tr, te in fl:
        m = HistGradientBoostingClassifier(**HGB).fit(X.iloc[tr], y[tr], sample_weight=W[tr])
        pr = m.predict_proba(X.iloc[te])
        out[te] = pr[:, 1] if binary else pr
    return out


def oof_reg(model, X, y, fl):
    out = np.zeros(len(d))
    for tr, te in fl:
        out[te] = model.fit(X.iloc[tr], y[tr], sample_weight=W[tr]).predict(X.iloc[te])
    return out


# ---- proxy segmentation: can the segment be identified without measuring consumption?
Xobs = base.drop(columns="log_usd_day").copy()
for dur in DUR_FEAT:
    Xobs[dcol(dur)] = ITEMS[dur].astype(int)
put("nFeatObs", str(Xobs.shape[1]))
pobs = oof_proba(Xobs, CLS - 1, FOLDS)
pred_obs = pobs.argmax(1) + 1
obs = class_metrics(CLS, pred_obs, W)
print("observables -> segment:", obs)
put("obsAcc", obs["acc"]); put("obsKappa", obs["kappa"], "{:.2f}"); put("obsFone", obs["f1"], "{:.2f}")
put("obsWithin", obs["within1"])
for k in K:
    put(f"obsRec{k}", obs["recall"][k - 1])
    put(f"obsPrec{k}", W[(pred_obs == k) & (CLS == k)].sum() / W[pred_obs == k].sum() * 100)
pm = pred_obs >= 4
put("obsMcpPrec", W[pm & MCP].sum() / W[pm].sum() * 100); put("obsMcpRec", W[pm & MCP].sum() / W[MCP].sum() * 100)
# where the misclassified households go: confusion matrix, % of each true segment
CM = np.array([[W[(CLS == a) & (pred_obs == b)].sum() / W[CLS == a].sum() * 100 for b in K] for a in K])
put("poorToExt", CM[1, 0]); put("poorToVuln", CM[1, 2]); put("affToMid", CM[4, 3])
# segment sizes implied by the model: counting hard labels (classify and count) against averaging the out-of-fold
# probabilities (probability averaging); and the multi-class Brier score against a constant prediction of the shares
HARD = np.array([share(pred_obs == k) for k in K]); SOFT = np.array([np.average(pobs[:, k - 1], weights=W) * 100 for k in K])
TRUE = seg.pct_hh.to_numpy()
for k in K:
    put(f"hard{k}", HARD[k - 1]); put(f"soft{k}", SOFT[k - 1])
put("hardMcp", HARD[3:].sum()); put("softMcp", SOFT[3:].sum())
put("hardMaxErr", np.abs(HARD - TRUE).max()); put("softMaxErr", np.abs(SOFT - TRUE).max())
put("hardVulnOver", HARD[2] - TRUE[2])
ONEHOT = np.column_stack([(CLS == k).astype(float) for k in K])
put("mBrier", np.average(((pobs - ONEHOT) ** 2).sum(1), weights=W), "{:.3f}")
put("mBrierRef", np.average(((TRUE / 100 - ONEHOT) ** 2).sum(1), weights=W), "{:.3f}")
# calibration by segment: mean predicted probability among households whose predicted probability for the segment
# falls in each decile, against the observed share; summarised as the weighted mean absolute gap (percentage points)
cal_gap = []
for k in K:
    q = pobs[:, k - 1]
    bins = np.minimum((q * 10).astype(int), 9)
    for b_ in range(10):
        m_ = bins == b_
        if W[m_].sum() > 0:
            cal_gap.append((W[m_].sum(), abs(np.average(q[m_], weights=W[m_]) - np.average(CLS[m_] == k, weights=W[m_]))))
cal_gap = np.array(cal_gap)
put("calGap", np.average(cal_gap[:, 1], weights=cal_gap[:, 0]) * 100)

# unsupervised, consumption-free benchmark: an asset index (first principal component of the standardised ownership
# and access indicators, as in Filmer and Pritchett), households ranked by it and assigned to segments in the
# proportions of the true segment shares (so the benchmark gets the segment sizes right by construction)
ASSET = [dcol(x) for x in DUR_FEAT] + ["smartphone", "internet", "bank_account", "grid_electricity", "owns_home", "owns_land"]
A_ = Xobs[ASSET].to_numpy(float)
Za = (A_ - np.average(A_, axis=0, weights=W)) / np.sqrt(np.average((A_ - np.average(A_, axis=0, weights=W)) ** 2, axis=0, weights=W))
ev, evec = np.linalg.eigh(np.cov(Za.T, aweights=W))
v1 = evec[:, -1] * np.sign(evec[:, -1].sum())
pca_score = Za @ v1
o_ = np.argsort(pca_score); cumw = np.empty(len(d)); cumw[o_] = np.cumsum(W[o_]) / W.sum() * 100
pca_cls = np.searchsorted(np.cumsum(TRUE)[:-1], cumw, side="left") + 1
pca = class_metrics(CLS, pca_cls, W)
put("pcaAcc", pca["acc"]); put("pcaKappa", pca["kappa"], "{:.2f}"); put("pcaWithin", pca["within1"])
put("pcaFone", pca["f1"], "{:.2f}"); put("pcaVar", ev[-1] / ev.sum() * 100, "{:.0f}"); put("nAsset", str(len(ASSET)))
put("pcaCorr", np.corrcoef(pca_score, np.log(pp))[0, 1], "{:.2f}")
for k in K:
    put(f"pcaRec{k}", pca["recall"][k - 1])
# the supervised model ranked the same way (expected segment from its probabilities), for a like-for-like comparison
exp_seg = pobs @ np.arange(1, 6)
o_ = np.argsort(exp_seg); cumw2 = np.empty(len(d)); cumw2[o_] = np.cumsum(W[o_]) / W.sum() * 100
gbr_rank = class_metrics(CLS, np.searchsorted(np.cumsum(TRUE)[:-1], cumw2, side="left") + 1, W)
put("gbRankAcc", gbr_rank["acc"]); put("gbRankKappa", gbr_rank["kappa"], "{:.2f}")
print("PCA index:", pca, "GB ranked:", gbr_rank)
# repeated cross-validation with different PSU folds
rep = [class_metrics(CLS, oof_proba(Xobs, CLS - 1, folds(CLS, sd)).argmax(1) + 1, W) for sd in (11, 23, 37)]
put("obsAccSd", np.std([obs["acc"]] + [r["acc"] for r in rep], ddof=1), "{:.1f}")
put("obsKappaSd", np.std([obs["kappa"]] + [r["kappa"] for r in rep], ddof=1), "{:.3f}")
# proxy-means-test benchmark: predict log consumption per person (OLS, as in PMT targeting) and cut at the lines
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import HistGradientBoostingRegressor
ylog = np.log(pp)
cut = lambda z: np.searchsorted(np.log(LINES), z, side="right") + 1
Xpmt = Xobs.fillna(Xobs.median())
pmt_ols = class_metrics(CLS, cut(oof_reg(LinearRegression(), Xpmt, ylog, FOLDS)), W)
pmt_hgb = class_metrics(CLS, cut(oof_reg(HistGradientBoostingRegressor(**HGB), Xobs, ylog, FOLDS)), W)
for lab, r in [("pmtOls", pmt_ols), ("pmtHgb", pmt_hgb)]:
    put(f"{lab}Acc", r["acc"]); put(f"{lab}Kappa", r["kappa"], "{:.2f}"); put(f"{lab}Within", r["within1"])
    put(f"{lab}RecFive", r["recall"][4]); put(f"{lab}RecTwo", r["recall"][1])
    for k in K:
        put(f"{lab}Rec{k}", r["recall"][k - 1])
# a short screener: eight questions chosen in advance (not by the data)
SHORT_Q = ["hhsize", "urban", "prov_punjab", "prov_sindh", "prov_kp", "prov_balochistan", "head_edu",
           dcol("Refrigerator"), dcol("Washing machine"), dcol("Air conditioner"), dcol("Car")]
put("nShortQ", "eight")
sh = class_metrics(CLS, oof_proba(Xobs[SHORT_Q], CLS - 1, FOLDS).argmax(1) + 1, W)
put("shortAcc", sh["acc"]); put("shortKappa", sh["kappa"], "{:.2f}"); put("shortWithin", sh["within1"])
# which characteristics matter: permutation importance on a held-out PSU split (drop in weighted accuracy)
from sklearn.inspection import permutation_importance
tr, te = FOLDS[0]
mfull = HistGradientBoostingClassifier(**HGB).fit(Xobs.iloc[tr], CLS[tr], sample_weight=W[tr])
pi = permutation_importance(mfull, Xobs.iloc[te], CLS[te], sample_weight=W[te], n_repeats=5, random_state=0,
                            scoring="accuracy")
imp_s = pd.Series(pi.importances_mean, index=Xobs.columns)
prov_cols = [c for c in imp_s.index if c.startswith("prov_")]
imp_s = pd.concat([imp_s.drop(prov_cols), pd.Series({"province": imp_s[prov_cols].sum()})]).sort_values(ascending=False)
imp_s.to_csv(TAB / "screener_importance.csv")
NICE = {"hhsize": "household size", "n_age_0_4": "number of children under five", "max_school": "highest schooling",
        "head_edu": "the head's education", "urban": "urban location", "province": "province", "n_earners": "earners",
        dcol("Air conditioner"): "air conditioner", dcol("Refrigerator"): "refrigerator", dcol("Car"): "car",
        dcol("Washing machine"): "washing machine", dcol("Microwave"): "microwave", dcol("Geyser"): "geyser",
        dcol("Motorcycle"): "motorcycle", dcol("Television"): "television", "share_literate": "literacy",
        "smartphone": "smartphone", "internet": "internet use", "bank_account": "account",
        "remit_abroad": "remittances", "head_age": "the head's age", "owns_land": "land", "owns_home": "home ownership",
        dcol("Laptop or computer"): "laptop", dcol("Air cooler"): "air cooler", dcol("Solar panel"): "solar panel",
        "grid_electricity": "grid electricity", "business": "business", "head_female": "female head"}
top5 = [NICE.get(c, c) for c in imp_s.index[:5]]
put("topFeat", ", ".join(top5[:-1]) + " and " + top5[-1])
print("importance:", imp_s.head(8).round(4).to_dict())
tex = [r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
       r"True $\downarrow$ / predicted & " + " & ".join(SHORT) + r" \\", r"\midrule"]
for a in K:
    tex.append(f"{NAMES[a - 1]} & " + " & ".join(
        (f"\\textbf{{{CM[a - 1, b - 1]:.1f}}}" if a == b else f"{CM[a - 1, b - 1]:.1f}") for b in K) + r" \\")
tex += [r"\midrule", "Precision & " + " & ".join(f"{float(num[f'obsPrec{k}']):.1f}" for k in K) + r" \\",
        r"\midrule", r"\% HH, true & " + " & ".join(f"{v:.1f}" for v in TRUE) + r" \\",
        r"\% HH, hard labels & " + " & ".join(f"{v:.1f}" for v in HARD) + r" \\",
        r"\% HH, probabilities & " + " & ".join(f"{v:.1f}" for v in SOFT) + r" \\",
        r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_confusion.tex").write_text("\n".join(tex), encoding="utf-8")

# ---- segment differences in ownership after holding household size, area and province fixed
ctrl = pd.DataFrame({"lhh": np.log(d.hhsize), "urban": URB.astype(int)})
for pv in ["punjab", "sindh", "kp", "balochistan"]:
    ctrl[f"p_{pv}"] = (d.province == pv).astype(int)
adj = {}
for tgt in TARGETS:
    Xc = ctrl.copy()
    for k in (2, 3, 4, 5):
        Xc[f"s{k}"] = (CLS == k).astype(int)
    lr = LogisticRegression(max_iter=2000).fit(Xc, ITEMS[tgt].astype(int), sample_weight=W)
    pred_at = {}
    for k in (3, 4):
        Xk = Xc.copy()
        for j in (2, 3, 4, 5):
            Xk[f"s{j}"] = int(j == k)
        pred_at[k] = np.average(lr.predict_proba(Xk)[:, 1], weights=W) * 100
    adj[tgt] = (pred_at[4] - pred_at[3], share(ITEMS[tgt], CLS == 4) - share(ITEMS[tgt], CLS == 3))
print("adjusted MC - vulnerable gaps (adjusted, raw):", adj)
put("adjGapMin", min(v[0] for v in adj.values()), "{:.0f}"); put("adjGapMax", max(v[0] for v in adj.values()), "{:.0f}")
put("rawGapMin", min(v[1] for v in adj.values()), "{:.0f}"); put("rawGapMax", max(v[1] for v in adj.values()), "{:.0f}")

# ---- look-alike households for five durables
# Main model (A): the screening characteristics and the other durables, no consumption, since firms cannot observe it.
# Comparisons: A + consumption, A without other durables, and consumption alone.
look = []
for tgt in TARGETS:
    yt = ITEMS[tgt].astype(int)
    fl = folds(yt)
    XA = Xobs.drop(columns=dcol(tgt))
    pA = oof_proba(XA, yt, fl)
    pB = oof_proba(XA.assign(log_usd_day=base.log_usd_day), yt, fl)
    pC = oof_proba(XA.drop(columns=[dcol(x) for x in DUR_FEAT if x != tgt]), yt, fl)
    pI, pL = np.zeros(len(d)), np.zeros(len(d))
    XL = XA.fillna(XA.median())
    for tr, te in fl:
        lr = LogisticRegression().fit(base[["log_usd_day"]].iloc[tr], yt[tr], sample_weight=W[tr])
        pI[te] = lr.predict_proba(base[["log_usd_day"]].iloc[te])[:, 1]
        # linear scorecard on the same characteristics as the main model (standardised, L2 penalty C = 1)
        lg = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))
        lg.fit(XL.iloc[tr], yt[tr], logisticregression__sample_weight=W[tr])
        pL[te] = lg.predict_proba(XL.iloc[te])[:, 1]
    non = yt == 0
    la = non & (pA >= 0.5)
    t_own = wmedian(pA[yt == 1], W[yt == 1])          # prevalence-relative cut-off: the median score of current owners
    auc = lambda q: roc_auc_score(yt, q, sample_weight=W)
    look.append(dict(item=tgt, own_pct=share(yt == 1), owners_m=W[yt == 1].sum() / 1e6,
                     auc=auc(pA), auc_logit=auc(pL), auc_cons=auc(pB), auc_nodur=auc(pC), auc_income=auc(pI),
                     ap_logit=average_precision_score(yt, pL, sample_weight=W),
                     t_own=t_own, la_own_m=W[non & (pA >= t_own)].sum() / 1e6,
                     expected_m=(W[non] * pA[non]).sum() / 1e6,
                     la_poor_pct=W[la & (CLS <= 2)].sum() / W[la].sum() * 100,
                     ap=average_precision_score(yt, pA, sample_weight=W),
                     ap_cons=average_precision_score(yt, pB, sample_weight=W),
                     ap_nodur=average_precision_score(yt, pC, sample_weight=W),
                     base_rate=np.average(yt, weights=W), brier=brier_score_loss(yt, pA, sample_weight=W),
                     brier_ref=brier_score_loss(yt, np.full(len(d), np.average(yt, weights=W)), sample_weight=W),
                     calib=np.average(pA, weights=W) / np.average(yt, weights=W),
                     la40_m=W[non & (pA >= 0.4)].sum() / 1e6, lookalike_m=W[la].sum() / 1e6,
                     la60_m=W[non & (pA >= 0.6)].sum() / 1e6,
                     la_cons_m=W[non & (pB >= 0.5)].sum() / 1e6, la_nodur_m=W[non & (pC >= 0.5)].sum() / 1e6,
                     la_vuln_pct=W[la & (CLS == 3)].sum() / W[la].sum() * 100,
                     la_mcp_pct=W[la & MCP].sum() / W[la].sum() * 100,
                     la_rural_pct=W[la & ~URB].sum() / W[la].sum() * 100,
                     nonowners_m=W[non].sum() / 1e6))
look = pd.DataFrame(look)
look.to_csv(TAB / "lookalike_demand.csv", index=False)
print(look.round(3).to_string())
SHORTP = {"Refrigerator": "Refrigerator", "Washing machine": "Washing machine", "Air conditioner": "Air conditioner",
          "Laptop or computer": "Laptop/PC", "Car": "Car"}
# Table 7a: model performance (out-of-fold, PSU folds)
tex = [r"\begin{tabular}{@{}lrrrrrrrr@{}}", r"\toprule",
       r"& & \multicolumn{5}{c}{AUC} & & \\", r"\cmidrule(lr){3-7}",
       r"Product & Own (m) & Model & Logit & +cons. & $-$dur. & Cons. & AP & Brier \\", r"\midrule"]
for _, r in look.iterrows():
    tex.append(f"{SHORTP[r['item']]} & {r.owners_m:.1f} & {r.auc:.2f} & {r.auc_logit:.2f} & {r.auc_cons:.2f} & "
               f"{r.auc_nodur:.2f} & {r.auc_income:.2f} & {r.ap:.2f} & {r.brier:.3f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_lookalike.tex").write_text("\n".join(tex), encoding="utf-8")
# Table 7b: look-alike households under fixed, prevalence-relative and probability-weighted definitions
tex = [r"\begin{tabular}{@{}lrrrrrrrrrrr@{}}", r"\toprule",
       r"& & \multicolumn{3}{c}{Cut-off (m)} & \multicolumn{2}{c}{Owner median} & & "
       r"\multicolumn{4}{c}{\% of look-alikes at 0.5} \\",
       r"\cmidrule(lr){3-5}\cmidrule(lr){6-7}\cmidrule(l){9-12}",
       r"Product & \% own & 0.4 & 0.5 & 0.6 & Cut-off & (m) & $\Sigma p$ (m) & Poor & Vuln. & MC+ & Rural \\", r"\midrule"]
for _, r in look.iterrows():
    tex.append(f"{SHORTP[r['item']]} & {r.own_pct:.1f} & {r.la40_m:.2f} & {r.lookalike_m:.2f} & {r.la60_m:.2f} & "
               f"{r.t_own:.2f} & {r.la_own_m:.2f} & {r.expected_m:.2f} & {r.la_poor_pct:.0f} & {r.la_vuln_pct:.0f} & "
               f"{r.la_mcp_pct:.0f} & {r.la_rural_pct:.0f} \\\\")
tex += [r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_lookalike_n.tex").write_text("\n".join(tex), encoding="utf-8")

lk = look.set_index("item")
for lab, kk in [("Refrigerator", "fridge"), ("Washing machine", "wm"), ("Air conditioner", "ac"),
                ("Laptop or computer", "pc"), ("Car", "car")]:
    for col, nm, f in [("auc", "Auc", "{:.2f}"), ("auc_cons", "AucCons", "{:.2f}"), ("auc_nodur", "AucNod", "{:.2f}"),
                       ("auc_income", "AucInc", "{:.2f}"), ("ap", "Ap", "{:.2f}"), ("ap_cons", "ApCons", "{:.2f}"),
                       ("ap_nodur", "ApNod", "{:.2f}"), ("base_rate", "Base", "{:.2f}"), ("brier", "Brier", "{:.3f}"),
                       ("brier_ref", "BrierRef", "{:.3f}"), ("lookalike_m", "Look", "{:.2f}"),
                       ("la40_m", "LookFour", "{:.2f}"), ("la60_m", "LookSix", "{:.2f}"),
                       ("la_cons_m", "LookCons", "{:.2f}"), ("la_nodur_m", "LookNod", "{:.2f}"),
                       ("la_mcp_pct", "LookMCP", "{:.0f}"), ("la_vuln_pct", "LookVuln", "{:.0f}"),
                       ("la_rural_pct", "LookRural", "{:.0f}"), ("calib", "Calib", "{:.2f}"),
                       ("auc_logit", "AucLogit", "{:.2f}"), ("t_own", "Town", "{:.2f}"), ("la_own_m", "LookOwn", "{:.2f}"),
                       ("expected_m", "LookExp", "{:.2f}"), ("la_poor_pct", "LookPoor", "{:.0f}"),
                       ("own_pct", "OwnPct", "{:.1f}")]:
        put(f"{kk}{nm}", lk[col][lab], f)
    put(f"{kk}Lift", lk.ap[lab] / lk.base_rate[lab], "{:.1f}")
rare = ["Air conditioner", "Laptop or computer", "Car"]
for col, nm in [("auc", "auc"), ("auc_logit", "aucLogit"), ("t_own", "tOwn"), ("auc_cons", "aucCons"), ("auc_nodur", "aucNod"), ("auc_income", "aucInc"),
                ("calib", "calib")]:
    put(f"{nm}Min", look[col].min(), "{:.2f}"); put(f"{nm}Max", look[col].max(), "{:.2f}")
put("apRareMin", lk.ap[rare].min(), "{:.2f}"); put("apRareMax", lk.ap[rare].max(), "{:.2f}")
put("baseRareMin", lk.base_rate[rare].min(), "{:.2f}"); put("baseRareMax", lk.base_rate[rare].max(), "{:.2f}")
put("liftRareMin", (lk.ap / lk.base_rate)[rare].min(), "{:.1f}"); put("liftRareMax", (lk.ap / lk.base_rate)[rare].max(), "{:.1f}")
put("lookTotal", look.lookalike_m.sum())
put("aucGainMin", (look.auc - look.auc_logit).min(), "{:.2f}"); put("aucGainMax", (look.auc - look.auc_logit).max(), "{:.2f}")
put("fridgeWmPoorM", (lk.lookalike_m * lk.la_poor_pct / 100)[["Refrigerator", "Washing machine"]].sum(), "{:.1f}")
put("nFeatLook", str(Xobs.shape[1] - 1))

# ================================================================== 9. wealth (Experiment 6 asset file)
a = pd.read_csv(WORK / "6_household_assets/tables/household_assets.csv").set_index("hhcode").reindex(d.hhcode)
tot = a.total_rs.to_numpy() / RS / 1000      # $ thousand (2023 PPP), value of the stock


put("assetMedAll", wmedian(tot, W), "{:.0f}"); put("assetMedMCP", wmedian(tot[MCP], W[MCP]), "{:.0f}")
for k in K:
    s = CLS == k
    put(f"assetMed{k}", wmedian(tot[s], W[s]), "{:.0f}")
    put(f"assetMedFx{k}", wmedian(tot[s], W[s]) * RS / FX, "{:.0f}")   # same value at the market exchange rate
put("assetMedFxAll", wmedian(tot, W) * RS / FX, "{:.0f}")
tex = [r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
       r"& \multicolumn{3}{c}{\% of households (SE)} & \multicolumn{2}{c}{Median assets (\$000)} \\",
       r"\cmidrule(lr){2-4}\cmidrule(l){5-6}",
       r"Segment & Remittances & Business & BISP & PPP & Market \\", r"\midrule"]
for k in K:
    s_ = CLS == k
    cell = lambda m: f"{share(m, s_):.1f} ({se_share(m, s_):.1f})"
    tex.append(f"{NAMES[k - 1]} & {cell(REM)} & {cell(BIZ)} & {cell(BISP)} & {wmedian(tot[s_], W[s_]):.0f} & "
               f"{wmedian(tot[s_], W[s_]) * RS / FX:.0f} \\\\")
tex += [r"\midrule", f"All households & {share(REM):.1f} ({se_share(REM):.1f}) & {share(BIZ):.1f} ({se_share(BIZ):.1f}) & "
        f"{share(BISP):.1f} ({se_share(BISP):.1f}) & {wmedian(tot, W):.0f} & {wmedian(tot, W) * RS / FX:.0f} \\\\",
        r"\bottomrule", r"\end{tabular}"]
(TEX / "tab_wealth.tex").write_text("\n".join(tex), encoding="utf-8")

# ================================================================== figures (static print figures: direct labels + axes)
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
CLASS_COLORS = ["#c24a1b", "#f0925e", "#8a8983", "#6da7ec", "#1c5cab"]   # validated in Experiment 3
TEXT_ON = ["white", INK, "white", INK, "white"]
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 8,
                     "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6, "savefig.bbox": "tight",
                     "savefig.pad_inches": 0.02, "pdf.fonttype": 42})


def save(fig, name):
    fig.savefig(FIG / f"{name}.pdf"); fig.savefig(FIG / f"{name}.png", dpi=200); plt.close(fig)


rng_lab = [f"<\\${f2(LINES[0])}", f"\\${f2(LINES[0])}–{f2(LINES[1])}", f"\\${f2(LINES[1])}–{f2(LINES[2])}",
           f"\\${f2(LINES[2])}–{f2(LINES[3])}", f">\\${f2(LINES[3])}"]

# Fig 1: households, people and consumption split into the five segments
fig, ax = plt.subplots(figsize=(3.45, 1.6))
bars = [("Households", seg.pct_hh), ("People", seg.pct_pop), ("Consumption", seg.pct_cons)]
for yi, (lab, vals) in enumerate(bars[::-1]):
    left = 0
    for k, v in enumerate(vals):
        ax.barh(yi, v, 0.62, left=left, color=CLASS_COLORS[k], edgecolor="white", linewidth=1.0)
        if v >= 5:
            ax.text(left + v / 2, yi, f"{v:.0f}", ha="center", va="center", fontsize=7, color=TEXT_ON[k])
        left += v
ax.set_yticks(range(3), [b[0] for b in bars[::-1]])
ax.set_xlim(0, 100); ax.set_xlabel("% of total")
ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)
ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in CLASS_COLORS],
          [f"{n} ({r})" for n, r in zip(NAMES, rng_lab)],
          ncol=2, fontsize=6.2, frameon=False, loc="lower center", bbox_to_anchor=(0.42, 1.0),
          handlelength=1.0, columnspacing=0.8)
save(fig, "fig1_segments")

# Fig 2: share of households at or above each line, World Bank lines marked
fig, ax = plt.subplots(figsize=(3.45, 1.95))
ax.plot(sens.line, sens.pct_hh, color="#1c5cab", lw=1.6)
ax.plot(sens.line, sens.pct_pop, color="#c24a1b", lw=1.6, ls=(0, (4, 2)))
ax.text(14, float(np.interp(14, sens.line, sens.pct_hh)) + 4, "Households", color=INK, fontsize=7)
ax.text(10.5, float(np.interp(10.5, sens.line, sens.pct_pop)) - 9, "People", color=INK, fontsize=7)
for L, wb in zip(LINES, ["\\$3.00", "\\$4.20", "\\$8.30", "\\$28"]):
    v = float(np.interp(L, sens.line, sens.pct_hh))
    ax.axvline(L, color=MUTED, lw=0.5, ls=":", zorder=0)
    ax.plot([L], [v], "o", ms=4, color="#1c5cab", mec="white", mew=0.8, zorder=3)
    ax.annotate(f"{v:.0f}%", (L, v), xytext=(4, 3), textcoords="offset points", fontsize=6.8, color=INK)
    ax.text(L + (-0.25 if wb == "\\$3.00" else 0.25 if wb == "\\$4.20" else 0), 101, wb,
            ha="right" if wb == "\\$3.00" else "left" if wb == "\\$4.20" else "center", va="bottom", fontsize=6.2, color=INK2)
ax.set_xlim(1, 36); ax.set_ylim(0, 100)
ax.set_xlabel("Line: consumption per person per day (2023 PPP \\$)")
ax.set_ylabel("% at or above line")
ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
save(fig, "fig2_sensitivity")

# Fig 3: ownership heat table by segment
heat_items = list(ITEMS.keys())
M = own.loc[heat_items, NAMES].to_numpy()
HEAT = LinearSegmentedColormap.from_list("heat", ["#f1f8f7", "#bfe3dc", "#6cbfb0", "#2a8c7d", "#0f5c52"])
fig, ax = plt.subplots(figsize=(3.45, 3.3))
ax.imshow(M, cmap=HEAT, vmin=0, vmax=100, aspect="auto")
for i in range(M.shape[0]):
    for j in range(M.shape[1]):
        ax.text(j, i, f"{M[i, j]:.0f}", ha="center", va="center", fontsize=6.8, color="white" if M[i, j] >= 55 else INK)
ax.set_xticks(range(5), ["Extreme\npoor", "Poor", "Vulner-\nable", "Middle\nclass", "Affluent"], fontsize=6.8)
ax.set_yticks(range(len(heat_items)), heat_items, fontsize=6.8)
ax.xaxis.tick_top(); ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
ax.set_xticks(np.arange(-.5, 5, 1), minor=True); ax.set_yticks(np.arange(-.5, len(heat_items), 1), minor=True)
ax.grid(which="minor", color="white", lw=1.2); ax.tick_params(which="minor", length=0)
save(fig, "fig3_ownership")

# Fig 4: diffusion 2010-11 -> 2024-25 (dumbbell)
dd = diff.sort_values("y2024")
fig, ax = plt.subplots(figsize=(3.45, 2.3))
yy = np.arange(len(dd))
ax.hlines(yy, dd.y2010, dd.y2024, color=GRID, lw=2.2, zorder=1)
ax.plot(dd.y2010, yy, "o", ms=5, color="#8a8983", mec="white", mew=0.8, zorder=2, label="2010-11 (Ghani 2014)")
ax.plot(dd.y2024, yy, "o", ms=5, color="#1c5cab", mec="white", mew=0.8, zorder=3, label="2024-25 (this study)")
for y_, (lab, r) in zip(yy, dd.iterrows()):
    ax.text(max(r.y2010, r.y2024) + 2.5, y_, f"{r.change_pts:+.0f}", va="center", fontsize=6.6, color=INK2)
ax.set_yticks(yy, dd.index, fontsize=7)
ax.set_xlim(0, 105); ax.set_xlabel("% of households owning")
ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)
ax.legend(fontsize=6.5, frameon=False, loc="lower right", handletextpad=0.3)
save(fig, "fig4_diffusion")

# ------------------------------------------------------------------ numbers.tex: \V{name} in Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.tex
lines = ["% Generated by ../analysis.py -- do not edit by hand. Use as \\V{name}."]
lines += [f"\\expandafter\\def\\csname n@{k}\\endcsname{{{v}}}" for k, v in num.items()]
(TEX / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
pd.Series(num).to_csv(TAB / "numbers.csv", header=["value"])
print(f"\nwrote {len(num)} numbers")
