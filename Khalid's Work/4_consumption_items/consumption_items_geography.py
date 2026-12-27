"""Experiment 4: meat consumption by class, and classes and meat by province and division (HIES 2024-25).

Unit of analysis: the household, weighted by the household weight. Per-person quantities are household-weighted
means of (household quantity / household size). Every estimate comes with a design-based 95% confidence interval
(strata = first 3 digits of prcode, PSU = prcode, Taylor linearisation), because division samples are small.

Classes: spending per person per day, 2023 PPP $, lines $3 / $6 / $10 / $20 (as in Experiments 1 and 3).
The PPP rate and the 14-day recall factor come from the hiespk package (../../hiespk), not from this script.

Run from this folder:  python consumption_items_geography.py
Writes tables/*.csv and charts/*.png, and prints the key numbers.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parent
RAW = ROOT / "HIES 2024_2025" / "Stata data"
sys.path.insert(0, str(ROOT / "hiespk" / "src"))
from hiespk import load_parameters, load_round                     # noqa: E402
from hiespk.specs import per_month, recall_rule                     # noqa: E402

TAB, FIG = HERE / "tables", HERE / "charts"
TAB.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)

# ----------------------------------------------------------------------------------------------- parameters (from hiespk)
par = load_parameters()
cpi = par[par.parameter == "cpi"].set_index("year").value
ppp23 = par[(par.parameter == "ppp_private_consumption") & (par.year == 2023)].value.item()
RS_PER_USD23 = ppp23 * (cpi[2024] + cpi[2025]) / 2 / cpi[2023]
DAYS = 365 / 12
CUTS = np.array([3, 6, 10, 20]) * DAYS * RS_PER_USD23
NAMES = ["Lower", "Lower-middle", "Middle", "Upper-middle", "Upper"]
RECALL = load_round("hies_2024_25")["modules"]["consumption"]["recall"]

# ----------------------------------------------------------------------------------------------- households
d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False,
                usecols=["hhcode", "prcode", "province", "region", "weight", "hhsize", "exp_total", "exp_food",
                         "exp_restaurants_hotels", "exp_per_person", "interview_date"])
d["food_pbs"] = d.exp_food + d.exp_restaurants_hotels       # PBS's "food" (Table 3.7.A) includes hotels and restaurants
d["cls"] = np.searchsorted(CUTS, d.exp_per_person, side="right") + 1
d["stratum"] = d.prcode // 100_000
d["div_code"] = d.prcode // 1_000_000

# division names from the PBS coding scheme (urban sheet: one row per division, code = division x 10)
cs = pd.read_excel(ROOT / "HIES 2024_2025/Coding-Scheme-HIES-2024-25-RUralUrban.xlsx", "Urban coding sheet", header=2)
cs = cs.dropna(subset=["PR code"])
DIV = {int(c) // 10: n.replace(" DIVISION", "").title() for c, n in zip(cs["PR code"], cs["Division"])}
DIV[61] = "Islamabad"
d["division"] = d.div_code.map(DIV)
assert d.division.notna().all()
PROV = {"punjab": "Punjab", "sindh": "Sindh", "kp": "Khyber Pakhtunkhwa", "balochistan": "Balochistan", "islamabad": "Islamabad"}
d["prov"] = d.province.map(PROV)

# ----------------------------------------------------------------------------------------------- meat items (Section 6A)
MEAT = {11201: "Beef", 11202: "Mutton", 11203: "Chicken", 11204: "Other poultry", 11301: "Fish"}
EGGS = 11409
raw = pd.read_stata(RAW / "sec_6a_consum_exp.dta", convert_categoricals=False,
                    columns=["hhcode", "itc", "q1", "v1", "q2", "v2", "q3", "v3", "q4", "v4"])
raw = raw[raw.itc.isin(list(MEAT) + [EGGS])].copy()
raw["hhcode"] = raw.hhcode.round().astype("int64")
raw["f"] = raw.itc.map(lambda c: per_month(recall_rule(c, RECALL)))      # 14-day recall -> per month (x 2.17)
assert raw.f.nunique() == 1, "all meat items should share one recall period"
raw["qty"] = raw[["q1", "q2", "q3", "q4"]].fillna(0).clip(lower=0).sum(axis=1) * raw.f
raw["rs"] = raw[["v1", "v2", "v3", "v4"]].fillna(0).clip(lower=0).sum(axis=1) * raw.f
raw["item"] = raw.itc.map({**MEAT, EGGS: "Eggs"})
qty = raw.pivot_table(index="hhcode", columns="item", values="qty", aggfunc="sum").reindex(d.hhcode).fillna(0)
rs = raw.pivot_table(index="hhcode", columns="item", values="rs", aggfunc="sum").reindex(d.hhcode).fillna(0)
MEATS = list(MEAT.values())
FOUR = ["Beef", "Mutton", "Chicken", "Fish"]                              # "other poultry" (27 households) is in totals only
qty["Meat & fish"] = qty[MEATS].sum(axis=1)
rs["Meat & fish"] = rs[MEATS].sum(axis=1)
# sensitivity: bought quantities only (q1). Eid-ul-Adha (7 June 2025) fell inside the fieldwork: households interviewed in the
# two weeks after it report sacrifice meat as own production or gifts. Those households are 3.7% of the sample, about what a
# 14-day window takes from a full year (3.8%), so Eid is fairly represented; "bought only" shows how much of meat it explains.
raw["qty_bought"] = raw.q1.fillna(0).clip(lower=0) * raw.f
bought = raw[raw.itc.isin(MEAT)].groupby("hhcode").qty_bought.sum().reindex(d.hhcode).fillna(0)
d["kg_pp_bought"] = bought.to_numpy() / d.hhsize.to_numpy()
idate = pd.to_datetime(d.interview_date)
EID = pd.Timestamp("2025-06-07")
eid_window = ((idate >= EID) & (idate < EID + pd.Timedelta(days=14))).to_numpy()
for c in qty.columns:
    d[f"kg_pp_{c}"] = qty[c].to_numpy() / d.hhsize.to_numpy()            # kg (eggs: number) per person per month
    d[f"ate_{c}"] = (qty[c].to_numpy() > 0) | (rs[c].to_numpy() > 0)
d["rs_meat"] = rs["Meat & fish"].to_numpy()
d["ate_any_meat"] = d[[f"ate_{c}" for c in ["Beef", "Mutton", "Chicken", "Other poultry"]]].any(axis=1)

# ----------------------------------------------------------------------------------------------- design-based estimates
STRATA, PSU, W = d.stratum.to_numpy(), d.prcode.to_numpy(), d.weight.to_numpy()


def est(y, mask=None, ratio_den=None):
    """Weighted mean of y over the households in mask (or ratio of totals y / ratio_den), with a 95% CI.

    Taylor linearisation, with-replacement PSUs within strata; households outside the mask stay in the design.
    """
    y = np.asarray(y, float)
    m = np.ones(len(y), bool) if mask is None else np.asarray(mask, bool)
    den = np.ones(len(y)) if ratio_den is None else np.asarray(ratio_den, float)
    wd = W * m
    R = (wd * y).sum() / (wd * den).sum()
    z = wd * (y - R * den) / (wd * den).sum()
    t = pd.DataFrame({"h": STRATA, "j": PSU, "z": z}).groupby(["h", "j"]).z.sum()
    g = t.groupby(level=0)
    n_h = g.transform("size")
    var = (n_h / (n_h - 1) * (t - g.transform("mean")) ** 2)[n_h > 1].sum()
    se = np.sqrt(var)
    return R, R - 1.96 * se, R + 1.96 * se


def profile(mask):
    """Key numbers for one group of households."""
    n = int(np.asarray(mask).sum())
    out = {"sample_households": n, "sample_psus": len(np.unique(PSU[mask])), "households_m": W[mask].sum() / 1e6}
    for k in range(1, 6):
        out[f"% {NAMES[k - 1]}"] = est(d.cls == k, mask)[0] * 100
    for name, y in [("% upper-middle or upper", d.cls >= 4), ("% lower", d.cls == 1)]:
        v, lo, hi = est(y, mask)
        out[name], out[name + " lo"], out[name + " hi"] = v * 100, lo * 100, hi * 100
    v, lo, hi = est(d.ate_any_meat, mask)
    out["% ate meat (14 days)"], out["% ate meat lo"], out["% ate meat hi"] = v * 100, lo * 100, hi * 100
    for c in FOUR:
        out[f"% ate {c.lower()}"] = est(d[f"ate_{c}"], mask)[0] * 100
    v, lo, hi = est(d["kg_pp_Meat & fish"], mask)
    out["meat & fish kg/person/month"], out["meat kg lo"], out["meat kg hi"] = v, lo, hi
    for c in FOUR:
        out[f"{c.lower()} kg/person/month"] = est(d[f"kg_pp_{c}"], mask)[0]
    out["meat & fish kg/person/month, bought only"] = est(d.kg_pp_bought, mask)[0]
    out["eggs/person/month"] = est(d["kg_pp_Eggs"], mask)[0]
    out["meat & fish Rs/household/month"] = est(d.rs_meat, mask)[0]
    out["meat & fish $/household/month (2023 PPP)"] = out["meat & fish Rs/household/month"] / RS_PER_USD23
    out["meat & fish % of food spending"] = est(d.rs_meat, mask, ratio_den=d.food_pbs)[0] * 100
    return out


ALL = np.ones(len(d), bool)
by_class = pd.DataFrame({NAMES[k - 1]: profile((d.cls == k).to_numpy()) for k in range(1, 6)} | {"All households": profile(ALL)}).T
by_region = pd.DataFrame({r.title(): profile((d.region == r).to_numpy()) for r in ["urban", "rural"]}).T
PROV_ORDER = ["Punjab", "Sindh", "Khyber Pakhtunkhwa", "Balochistan", "Islamabad"]
by_prov = pd.DataFrame({p: profile((d.prov == p).to_numpy()) for p in PROV_ORDER} | {"Pakistan": profile(ALL)}).T
by_div = pd.DataFrame({dv: profile((d.division == dv).to_numpy()) for dv in sorted(d.division.unique())}).T
by_div.insert(0, "province", d.groupby("division").prov.first().reindex(by_div.index))
by_div["small sample (<300 households or <25 PSUs)"] = (by_div.sample_households < 300) | (by_div.sample_psus < 25)
rural_districts = d[d.region == "rural"].groupby("stratum").size()

for name, t in [("meat_by_class", by_class), ("by_urban_rural", by_region), ("by_province", by_prov), ("by_division", by_div)]:
    t.to_csv(TAB / f"{name}.csv", float_format="%.3f", index_label="group")

# ----------------------------------------------------------------------------------------------- print
pd.set_option("display.width", 250, "display.max_columns", 40, "display.float_format", "{:,.2f}".format)
print(f"Rs per 2023 PPP $ (from hiespk): {RS_PER_USD23:.2f}; meat recall factor per month: {raw.f.iloc[0]:.4f}")
show = ["sample_households", "% ate meat (14 days)", "% ate beef", "% ate mutton", "% ate chicken", "% ate fish",
        "meat & fish kg/person/month", "beef kg/person/month", "mutton kg/person/month", "chicken kg/person/month",
        "fish kg/person/month", "meat & fish kg/person/month, bought only", "eggs/person/month",
        "meat & fish Rs/household/month", "meat & fish % of food spending"]
print("\nBY CLASS\n", by_class[show].T)
print("\nBY URBAN/RURAL\n", by_region[show].T)
print("\nBY PROVINCE\n", by_prov[["sample_households"] + [f"% {n}" for n in NAMES] + ["% ate meat (14 days)", "meat & fish kg/person/month", "meat & fish % of food spending"]])
print(f"\nHouseholds interviewed in the 14 days from Eid-ul-Adha (7 Jun 2025): {eid_window.mean()*100:.1f}% of the sample "
      f"(a 14-day window would be {14/365*100:.1f}% of a full year)")
print("\nBY DIVISION\n", by_div[["province", "sample_households", "sample_psus", "% upper-middle or upper", "% upper-middle or upper lo",
                                 "% upper-middle or upper hi", "% lower", "% ate meat (14 days)", "meat & fish kg/person/month",
                                 "meat kg lo", "meat kg hi"]].sort_values(["province", "% upper-middle or upper"]))
print(f"\nRural districts in the data: {len(rural_districts)}; sample households per district: median {rural_districts.median():.0f}, "
      f"min {rural_districts.min()}, max {rural_districts.max()}")

# =============================================================================================== charts
INK, INK2, GRID, AXIS, NAVY = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b"
CLASS_COLORS = ["#c24a1b", "#f0925e", "#8a8983", "#6da7ec", "#1c5cab"]    # as in the Experiment 3 infographic
MEAT_COLORS = {"Chicken": "#eda100", "Beef": "#52514e", "Mutton": "#6250d6", "Fish": "#008300"}   # validated; no class hues
RANGES = ["< $3", "$3-6", "$6-10", "$10-20", "> $20"]
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": AXIS,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "text.parse_math": False,
    "savefig.dpi": 200, "savefig.bbox": "tight", "figure.facecolor": "white",
})
SOURCE = "Source: HIES 2024-25 (PBS), household-weighted. Classes: spending per person per day, 2023 PPP $."


def text_on(hexcolor):
    r, g, b = (int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return INK if 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.3 else "white"


# ---- 1. meat by class
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.6), gridspec_kw={"wspace": 0.28})
x = np.arange(5)
cls_rows = by_class.loc[NAMES]
bottom = np.zeros(5)
for meat in ["Chicken", "Beef", "Mutton", "Fish"]:
    v = cls_rows[f"{meat.lower()} kg/person/month"].to_numpy(float)
    a1.bar(x, v, 0.62, bottom=bottom, color=MEAT_COLORS[meat], edgecolor="white", linewidth=1, label=meat)
    bottom += v
total = cls_rows["meat & fish kg/person/month"].to_numpy(float)
for i in range(5):
    a1.text(i, total[i] + 0.04, f"{total[i]:.2f} kg", ha="center", va="bottom", fontsize=9, fontweight="bold")
a1.set_xticks(x, [f"{n}\n{r}" for n, r in zip(NAMES, RANGES)], fontsize=8.3)
a1.set_ylabel("kg per person per month"); a1.set_ylim(0, 2.5)
a1.yaxis.grid(True, color=GRID, lw=0.6); a1.set_axisbelow(True)
h, l = a1.get_legend_handles_labels()
a1.legend(h[::-1], l[::-1], loc="upper left", fontsize=8.5)
a1.set_title("Meat and fish eaten per person per month", loc="left", fontsize=11, fontweight="bold", color=NAVY)

def spread(values, gap):
    """Label positions at least `gap` apart, kept in the order of the values."""
    order = np.argsort(values)
    pos = np.array(values, float)
    for a, b in zip(order[:-1], order[1:]):
        pos[b] = max(pos[b], pos[a] + gap)
    return pos


starts, ends = [], []
for meat in ["Chicken", "Beef", "Mutton", "Fish"]:
    v = cls_rows[f"% ate {meat.lower()}"].to_numpy(float)
    a2.plot(x, v, color=MEAT_COLORS[meat], lw=2, marker="o", markersize=6, markeredgecolor="white", markeredgewidth=1.2)
    starts.append(v[0]); ends.append(v[-1])
for meat, v0, y0, v1, y1 in zip(["Chicken", "Beef", "Mutton", "Fish"], starts, spread(starts, 4.5), ends, spread(ends, 4.5)):
    a2.text(4.15, y1, f"{meat} {v1:.0f}%", va="center", fontsize=8.5, color=INK)
    a2.text(-0.15, y0, f"{v0:.0f}%", va="center", ha="right", fontsize=8, color=INK2)
a2.set_xticks(x, [f"{n}\n{r}" for n, r in zip(NAMES, RANGES)], fontsize=8.3)
a2.set_xlim(-0.55, 5.1); a2.set_ylim(0, 100); a2.set_ylabel("% of households")
a2.yaxis.grid(True, color=GRID, lw=0.6); a2.set_axisbelow(True)
a2.set_title("Households that ate each meat in the last 14 days", loc="left", fontsize=11, fontweight="bold", color=NAVY)
bought_txt = " / ".join(f"{v:.2f}" for v in cls_rows["meat & fish kg/person/month, bought only"])
fig.text(0.125, -0.07, SOURCE + " Monthly amounts from a 14-day recall (x 2.17).\nMeat includes Eid-ul-Adha sacrifice meat "
         f"(own or received as gifts); counting bought meat only, the class totals are {bought_txt} kg.",
         fontsize=7.5, color=INK2, linespacing=1.4)
fig.savefig(FIG / "meat_by_class.png"); plt.close(fig)

# ---- 2. classes by province
rows = PROV_ORDER + ["Pakistan"]
fig, ax = plt.subplots(figsize=(10, 3.6))
y = np.r_[np.arange(len(rows) - 1)[::-1] + 1.4, 0]
for yy, p in zip(y, rows):
    left = 0
    for k, n in enumerate(NAMES):
        v = by_prov.loc[p, f"% {n}"]
        ax.barh(yy, v, 0.7, left=left, color=CLASS_COLORS[k], edgecolor="white", linewidth=1)
        if v >= 5:
            ax.text(left + v / 2, yy, f"{v:.0f}", ha="center", va="center", fontsize=8.5, color=text_on(CLASS_COLORS[k]),
                    fontweight="bold" if p == "Pakistan" else "normal")
        left += v
ax.set_yticks(y, [f"{p}  ({int(by_prov.loc[p, 'sample_households']):,} hh)" for p in rows], fontsize=9)
ax.get_yticklabels()[-1].set_fontweight("bold")
ax.set_xlim(0, 100); ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
ax.spines["left"].set_visible(False)
ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in CLASS_COLORS], [f"{n} {r}" for n, r in zip(NAMES, RANGES)],
          loc="lower left", bbox_to_anchor=(0, 1.0), ncol=5, fontsize=8.3, handlelength=1, columnspacing=1.2)
ax.set_title("Class composition by province, % of households", loc="left", fontsize=11, fontweight="bold", color=NAVY, pad=26)
fig.text(0.125, -0.04, SOURCE + " Islamabad: small sample (212 households), so its shares are imprecise.", fontsize=7.5, color=INK2)
fig.savefig(FIG / "classes_by_province.png"); plt.close(fig)

# ---- 3. divisions: % upper-middle or upper, and meat, with 95% confidence intervals
order, ypos, heads, yv = [], [], [], 0.0
for p in PROV_ORDER:
    sub = by_div[by_div.province == p].sort_values("% upper-middle or upper", ascending=False)
    heads.append((yv, p)); yv += 1
    for dv in sub.index:
        order.append(dv); ypos.append(yv); yv += 1
    yv += 0.4
ypos = np.array(ypos)
fig, (b1, b2) = plt.subplots(1, 2, figsize=(11, 10.5), sharey=True, gridspec_kw={"wspace": 0.06})
t = by_div.loc[order]
small = t["small sample (<300 households or <25 PSUs)"].to_numpy(bool)
for ax, col, lo, hi, nat, xlabel, title, fmt in [
        (b1, "% upper-middle or upper", "% upper-middle or upper lo", "% upper-middle or upper hi",
         by_prov.loc["Pakistan", "% upper-middle or upper"], "% of households", "Upper-middle or upper class ($10+ a day)",
         "Pakistan {:.0f}%"),
        (b2, "meat & fish kg/person/month", "meat kg lo", "meat kg hi",
         by_prov.loc["Pakistan", "meat & fish kg/person/month"], "kg per person per month", "Meat and fish eaten per person per month",
         "Pakistan {:.2f} kg")]:
    ax.hlines(ypos, t[lo], t[hi], color=AXIS, lw=2.2, zorder=1)
    ax.scatter(t[col][~small], ypos[~small], s=34, color=NAVY, zorder=3, edgecolor="white", linewidth=0.8)
    ax.scatter(t[col][small], ypos[small], s=34, facecolor="white", edgecolor=NAVY, linewidth=1.4, zorder=3)
    ax.axvline(nat, color=INK2, lw=0.9, zorder=0)
    ax.annotate(fmt.format(nat), (nat, -1.0), xytext=(4, 0), textcoords="offset points", ha="left", va="center",
                fontsize=8, color=INK2)
    ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_xlabel(xlabel); ax.spines["left"].set_visible(False)
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold", color=NAVY, pad=18)
    for yh, p in heads[1:]:
        ax.axhline(yh - 0.2, color=AXIS, lw=0.6)
b1.set_yticks(ypos, order, fontsize=8.6)
for yh, p in heads:
    b1.text(-0.012, yh, p.upper(), transform=b1.get_yaxis_transform(), ha="right", va="center", fontsize=8.3,
            fontweight="bold", color=NAVY)
b1.set_ylim(yv - 0.2, -1.6)
b1.set_xlim(0, 70); b2.set_xlim(0, 1.4)
fig.text(0.125, 0.035, "Dots: estimate; bars: 95% confidence interval (design-based: strata and PSUs). Hollow dots: small sample "
         "(under 300 households or 25 PSUs), read with caution.\nDivision = first two digits of the PSU code (PBS coding scheme), "
         "urban and rural households together. Vertical line = Pakistan.\n" + SOURCE, fontsize=7.5, color=INK2, linespacing=1.4)
fig.savefig(FIG / "divisions.png"); plt.close(fig)
print("charts written to", FIG)
