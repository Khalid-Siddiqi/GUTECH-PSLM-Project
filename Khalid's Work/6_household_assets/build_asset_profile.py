"""Experiment 6: household assets (wealth) by social class, HIES 2024-25, laid out like Table 9 of Ghani (2014),
"Emerging Middle Class in Pakistan: How it consumes, earns and saves" (PSLM 2010-11, p. 29).

Output: one A4 landscape page with the share of total household asset value in each asset type (A1-A6), for
Pakistan, urban, rural, the 5 classes, and the 5 classes within urban and within rural areas.
The CSV tables also keep per-household means and medians, ownership rates, a reported-values-only version and a
comparison with Ghani's 2010-11 table.

Unit: the household (household weight). Asset shares are aggregate shares: sum over households of weight x asset value
divided by sum of weight x total assets. Asset definitions and the filled-in parts (durable prices, farm-sheet land,
owner-occupied homes with no value) are in asset_data.py and README.md.

Run from this folder:  python build_asset_profile.py
"""
import textwrap

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import asset_data as A
from asset_data import ASSETS, ASSET_NAMES, CLASS_NAMES, CLASS_RANGES, FIG, RS_PER_USD23, TAB, W, d, wmedian

urban = (d.region == "urban").to_numpy()
ALL = np.ones(len(d), bool)
SMALL_N = 300

# ----------------------------------------------------------------------------------------------- columns of Table 9
SHORT = ["Lower", "Lower-\nmiddle", "Middle", "Upper-\nmiddle", "Upper"]
COLS = [("All Pk", "Pakistan", "All Pk", "", ALL, ALL),
        ("Urban", "Pakistan", "Urban", "", urban, ALL),
        ("Rural", "Pakistan", "Rural", "", ~urban, ALL)]
for blk, area, parent in [("C", None, ALL), ("U", urban, urban), ("R", ~urban, ~urban)]:
    head = {"C": "By class", "U": "Urban, by class", "R": "Rural, by class"}[blk]
    for k in range(1, 6):
        mask = (d.cls == k).to_numpy() & (ALL if area is None else area)
        COLS.append((f"{blk}{k}", head, SHORT[k - 1], CLASS_RANGES[k - 1], mask, parent))


def shares(mask, version=""):
    v = d.loc[mask, [f"{a}{version}_rs" for a in ASSETS]].mul(W[mask], axis=0).sum()
    return (v / v.sum() * 100).to_numpy()


def profile(mask, parent, version=""):
    tot = d[f"total{version}_rs"]
    s = shares(mask, version)
    return {**{a: s[i] for i, a in enumerate(ASSETS)}, "Total": s.sum(),
            "mean_k": np.average(tot[mask], weights=W[mask]) / RS_PER_USD23 / 1e3,
            "median_k": wmedian(tot[mask], W[mask]) / RS_PER_USD23 / 1e3,
            "loans_pct": (d.loans_rs[mask] * W[mask]).sum() / (tot[mask] * W[mask]).sum() * 100,
            "hh_m": W[mask].sum() / 1e6,
            "hh_pct": W[mask].sum() / W[parent].sum() * 100,
            "n": int(mask.sum())}


T = pd.DataFrame({key: profile(m, p) for key, _, _, _, m, p in COLS})
T_REP = pd.DataFrame({key: profile(m, p, "_rep") for key, _, _, _, m, p in COLS})
for t in (T, T_REP):
    assert np.allclose(t.loc["Total"], 100)
assert abs(T.loc["hh_pct", [f"C{k}" for k in range(1, 6)]].sum() - 100) < 1e-6
LABEL = {key: (head + ": " if head != "Pakistan" else "") + lab.replace("-\n", "-") for key, head, lab, *_ in COLS}
for t, name in [(T, "asset_profile_table9"), (T_REP, "asset_profile_table9_reported_only")]:
    out = t.rename(columns=LABEL).rename(index={**{a: f"{a} {ASSET_NAMES[a]} (% of assets)" for a in ASSETS},
                                                "mean_k": "Mean assets per household ($ thousand, 2023 PPP)",
                                                "median_k": "Median assets per household ($ thousand, 2023 PPP)",
                                                "loans_pct": "Loans owed (% of assets)", "hh_m": "Households (million)",
                                                "hh_pct": "% of households (of Pakistan / urban / rural)",
                                                "n": "Sample households"})
    out.to_csv(TAB / f"{name}.csv", float_format="%.4f")

# ----------------------------------------------------------------------------------------------- per class: mean values, ownership
GROUPS = {"All households": ALL} | {CLASS_NAMES[k - 1]: (d.cls == k).to_numpy() for k in range(1, 6)}
VAL_COLS = [f"{a}_rs" for a in ASSETS] + ["total_rs", "loans_rs"]
MEAN = pd.DataFrame({g: [np.average(d.loc[m, c], weights=W[m]) / RS_PER_USD23 / 1e3 for c in VAL_COLS]
                     for g, m in GROUPS.items()}, index=[*ASSETS, "Total", "Loans"])
OWN = pd.DataFrame({g: [np.average(d.loc[m, c] > 0, weights=W[m]) * 100 for c in VAL_COLS]
                    for g, m in GROUPS.items()}, index=[*ASSETS, "Any asset", "Loans"])
MEDIAN_HOLDERS = pd.DataFrame({g: [wmedian(d.loc[m & (d[c] > 0).to_numpy(), c], W[m & (d[c] > 0).to_numpy()])
                                   / RS_PER_USD23 / 1e3 for c in VAL_COLS] for g, m in GROUPS.items()},
                              index=[*ASSETS, "Total", "Loans"])
pd.concat({"mean value per household ($ thousand)": MEAN, "% of households owning": OWN,
           "median value among owners ($ thousand)": MEDIAN_HOLDERS}).to_csv(TAB / "asset_values_by_class.csv",
                                                                             float_format="%.4f")
A.PRICES.to_csv(TAB / "durable_resale_prices.csv", float_format="%.2f")
keep = ["region", "province", "weight", "hhsize", "exp_per_person", "cls", "gcls"] + \
       [f"{a}{v}_rs" for a in ASSETS for v in ("", "_rep")] + ["total_rs", "total_rep_rs", "loans_rs", "land_fill_rs",
                                                               "home_fill_rs", "savings_rs", "jewellery_rs", "securities_rs"]
d[keep].to_csv(TAB / "household_assets.csv", float_format="%.2f")

# ----------------------------------------------------------------------------------------------- Ghani (2014) Table 9, 2010-11
GHANI = pd.DataFrame({          # A1..A6, % of total asset value (p. 29)
    "All Pk": [5.0, 60.0, 1.7, 8.3, 14.4, 10.7], "Urban": [2.6, 58.0, 2.0, 0.7, 23.0, 13.7],
    "Rural": [6.2, 61.0, 1.5, 12.2, 9.9, 9.1], "LC": [3.4, 63.6, 1.0, 9.1, 14.7, 8.3],
    "MC": [6.2, 57.3, 2.1, 7.8, 14.0, 12.7], "UC": [7.5, 52.3, 5.5, 1.1, 21.5, 12.0],
    "LMC": [5.4, 58.2, 1.8, 8.6, 13.8, 12.3], "UMC": [9.3, 53.9, 3.1, 4.9, 14.5, 14.3]}, index=ASSETS)
gm = {"All Pk": ALL, "Urban": urban, "Rural": ~urban, "LC": (d.gcls == 1).to_numpy(),
      "MC": d.gcls.isin([2, 3]).to_numpy(), "UC": (d.gcls == 4).to_numpy(), "LMC": (d.gcls == 2).to_numpy(),
      "UMC": (d.gcls == 3).to_numpy()}
G24 = pd.DataFrame({c: shares(m, "_rep") for c, m in gm.items()}, index=ASSETS)
G24C = pd.DataFrame({c: shares(m) for c, m in gm.items()}, index=ASSETS)
pd.concat({"2010-11 (Ghani 2014)": GHANI, "2024-25 reported only": G24, "2024-25 complete": G24C}).to_csv(
    TAB / "ghani_2010_11_vs_2024_25.csv", float_format="%.4f")

pd.set_option("display.width", 250, "display.float_format", "{:,.1f}".format)
print(T.rename(columns=lambda c: c[:6]).to_string())
print(MEAN.to_string()); print(OWN.to_string()); print(pd.concat({"2010-11": GHANI, "2024-25": G24}, axis=1).to_string())
print(A.NOTE)

# =============================================================================================== pages
INK, INK2, MUTED, GRID, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#0d366b", "#f3f5f9"
# asset-type markers beside the row labels (validated palette: adjacent CVD dE >= 10.2, normal-vision >= 21.8)
ASSET_COLORS = dict(zip(ASSETS, ["#008a17", "#6a4ce2", "#f2a600", "#ec4647", "#00b894", "#257de0"]))
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "3 Dec 2026"
plt.rcParams.update({"font.family": "Segoe UI", "text.color": INK, "text.parse_math": False, "pdf.fonttype": 42,
                     "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.labelcolor": INK2})
W_MM, H_MM = 297, 210
fx = lambda mm: mm / W_MM
fy = lambda mm: 1 - mm / H_MM
LEFT, RIGHT = 12, 285
RATE = f"$1 = Rs {RS_PER_USD23:.2f}"
SOURCE = ("Source: Pakistan Bureau of Statistics, Household Integrated Economic Survey (HIES) 2024-25, 30,123 households; "
          "author's calculations. Layout follows J. A. Ghani (2014), Emerging Middle Class in Pakistan, KSBL Working Paper "
          "2014-11, Table 9 (PSLM 2010-11).")
CLASS_DEF = ("Classes: household consumption per person per day in 2023 purchasing power parity (PPP) dollars "
             f"({RATE}): Lower under $3, Lower-middle $3–6, Middle $6–10, Upper-middle $10–20, Upper over $20.")
ASSET_DEF = ("A1 expected sale value of agricultural land owned; A2 residential buildings (completed or under "
             "construction); A3 non-agricultural land and commercial buildings; A4 sale value of animals owned now; "
             "A5 the 35 Section 7 durables owned: HIES 2024-25 records the number of each item but not its value, so "
             "each item is valued at its median resale price in the survey (amount received ÷ number sold by "
             "households that sold one during the year; e.g. car Rs 825,000, motorcycle Rs 45,000, fridge Rs 40,000). "
             "Second-hand prices make A5 a lower bound; mobile phones and computers are not in Section 7. A6 net savings, gold, silver and jewellery, shares and securities.")
FILL_NOTE = (f"Two gaps in the survey are filled: owned farm land recorded only on the agricultural sheet (acres, no "
             f"value; {A.NOTE['farm_land_filled']:,} households) is valued at the median price per acre in the same "
             f"district, and owner-occupied homes with no reported value ({A.NOTE['homes_filled']:,} households) "
             f"get the median value of homes of the same class in the same division and area. Filled values are "
             f"{A.NOTE['fill_share_of_assets_%']:.0f}% of all assets.")


def new_page():
    return plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))


def text(fig, x, y, s, **kw):
    kw.setdefault("va", "center")
    return fig.text(fx(x), fy(y), s, **kw)


def hline(fig, y, colour, lw=0.9, x0=LEFT, x1=RIGHT):
    fig.add_artist(plt.Line2D([fx(x0), fx(x1)], [fy(y)] * 2, color=colour, lw=lw))


def rect(fig, x, y, w, h, colour, z=-1):
    fig.add_artist(plt.Rectangle((fx(x), fy(y + h)), w / W_MM, h / H_MM, facecolor=colour, edgecolor="none", zorder=z))


def header(fig, title, sub):
    text(fig, LEFT, 11, title, fontsize=15, fontweight="bold", color=NAVY)
    text(fig, LEFT, 18, sub, fontsize=8.5, color=INK2)


def footer(fig, notes, y_notes, page, width=200):
    hline(fig, y_notes, AXIS, 0.7)
    text(fig, LEFT, y_notes + 2, "\n".join(textwrap.wrap(notes, width)), fontsize=6.8, color=INK2, va="top",
         linespacing=1.5)
    name = fig.text(fx(LEFT), fy(203), AUTHOR, fontsize=8, fontweight="bold", va="top")
    fig.canvas.draw()
    fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(203), f", {INSTITUTION}", fontsize=8, va="top")
    fig.text(fx(RIGHT), fy(203), DATE, fontsize=8, va="top", ha="right")


# ------------------------------------------------------------------------------- page 1: Table 9, 2024-25
p1 = new_page()
header(p1, "Household Asset Profile by Social Class, Pakistan 2024-25",
       "Share of total household asset value held in each type of asset (%), by area and social class. "
       "Laid out like Table 9 of Ghani (2014), PSLM 2010-11.")
LABEL_W, GAP = 50, 2.5
blocks = ["Pakistan", "By class", "Urban, by class", "Rural, by class"]
cw = (RIGHT - LEFT - LABEL_W - GAP * (len(blocks) - 1)) / len(COLS)
X = {}                                                     # right edge of each column
x = LEFT + LABEL_W
prev = None
for key, head, *_ in COLS:
    if prev is not None and head != prev:
        x += GAP
    x += cw
    X[key] = x
    prev = head
BLOCK_C = {"Pakistan": "#52514e", "By class": NAVY, "Urban, by class": "#1c5cab", "Rural, by class": "#3f8a3a"}
HY = 27
for b in blocks:
    ks = [k for k, h, *_ in COLS if h == b]
    x0, x1 = X[ks[0]] - cw, X[ks[-1]]
    rect(p1, x0, HY - 3.2, x1 - x0, 6.4, BLOCK_C[b])
    text(p1, (x0 + x1) / 2, HY, b, fontsize=8.5, fontweight="bold", color="white", ha="center")
small = []
for key, head, lab, rng, mask, _ in COLS:
    star = "*" if T.loc["n", key] < SMALL_N else ""
    if star:
        small.append(f"{LABEL[key]} ({int(T.loc['n', key])})")
    text(p1, X[key] - cw / 2, 35, lab + star, fontsize=7.4, fontweight="bold", ha="center", linespacing=1.05)
    if rng:
        text(p1, X[key] - cw / 2, 40.2, rng, fontsize=6.4, color=INK2, ha="center")
text(p1, LEFT + 1, 37, "2024-25", fontsize=9, fontweight="bold", color=INK2)
TOP = 43
hline(p1, TOP, NAVY, 1.0)
ROWS1 = [(a, A.ASSET_LONG[a].replace(" (non-agri land, commercial)", ""), "{:.1f}%") for a in ASSETS] + \
        [("Total", "Total", "{:.0f}%")]
RH = 7.4
y = TOP + 0.6
for i, (key, lab, fmt) in enumerate(ROWS1):
    if key == "Total":
        hline(p1, y + 0.2, AXIS, 0.6)
    elif i % 2 == 0:
        rect(p1, LEFT, y, RIGHT - LEFT, RH, PANEL)
    rect(p1, LEFT + 0.6, y + 1.6, 1.6, RH - 3.2, ASSET_COLORS[key], 0) if key != "Total" else None
    text(p1, LEFT + 3.6, y + RH / 2, lab, fontsize=8.6, fontweight="bold")
    for c in X:
        text(p1, X[c] - 1.2, y + RH / 2, fmt.format(T.loc[key, c]), fontsize=8.2, ha="right",
             fontweight="bold" if key == "Total" or c == "All Pk" else "normal",
             color=NAVY if c == "All Pk" else INK)
    y += RH
hline(p1, y + 0.4, NAVY, 1.0)
y += 2.6
text(p1, LEFT + 1, y + 2, "PER HOUSEHOLD", fontsize=7.4, fontweight="bold", color=INK2)
y += 4.5
MEMO = [("mean_k", "Mean assets ($ thousand)", "{:,.1f}"), ("median_k", "Median assets ($ thousand)", "{:,.1f}"),
        ("n", "Sample households", "{:,.0f}")]
RH2 = 6.4
for i, (key, lab, fmt) in enumerate(MEMO):
    if i % 2 == 0:
        rect(p1, LEFT, y, RIGHT - LEFT, RH2, PANEL)
    text(p1, LEFT + 3.6, y + RH2 / 2, lab, fontsize=8.2, fontweight="normal" if key == "n" else "bold")
    for c in X:
        text(p1, X[c] - 1.2, y + RH2 / 2, fmt.format(T.loc[key, c]), fontsize=7.9, ha="right",
             color=INK2 if key == "n" else INK)
    y += RH2
hline(p1, y + 0.4, NAVY, 1.0)
NOTES1 = ("Shares: each asset's value summed over all households in the column ÷ their total assets, weighted by the "
          "household weight; each column adds to 100%. Mean and median: total assets A1–A6 per household, weighted by "
          "the household weight; wealth is very unequal, so the median is the typical household and the mean is pulled "
          "up by the wealthiest. Sample households: surveyed households behind each column. " + ASSET_DEF + " " + FILL_NOTE + " Money in 2023 PPP dollars "
          f"({RATE}). " + CLASS_DEF + " "
          + (f"*Fewer than {SMALL_N} sample households, indicative only: {'; '.join(small)}. " if small else "")
          + SOURCE)
footer(p1, NOTES1, y + 4, 1, width=240)

p1.savefig(FIG / "asset_profile_2024_25.png", dpi=200)
try:
    p1.savefig(FIG / "asset_profile_2024_25.pdf")
    print("wrote", FIG / "asset_profile_2024_25.pdf")
except PermissionError:
    print("PNG written; close asset_profile_2024_25.pdf in your PDF viewer and run again to update the PDF")
