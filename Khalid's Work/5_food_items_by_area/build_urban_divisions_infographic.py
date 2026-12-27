"""One-page A4 (landscape) infographic: food and daily items in the urban areas of Pakistan's 12 largest urban divisions.

Divisions: the 12 divisions with the largest urban population (HIES 2024-25 weighted), which together hold about
82% of urban Pakistan. Each column is the URBAN part of the division; the reference column is all urban Pakistan.

Measures (unit: the household, weighted by the household weight):
    items      amount per person per month = household-weighted mean of (household amount / household size);
               fruit, vegetables and eating out in 2023 PPP dollars
    market     urban households and population; consumption per capita = total consumption / population ($ a day);
               total consumption ($ bn a year); % of households in the upper-middle and upper classes ($10+ a day)
Colour: amount relative to the urban Pakistan average, shown only where the division differs from the rest of urban
Pakistan at the 95% level (design-based test, strata and PSUs); otherwise the cell is neutral grey.

Run from this folder:  python build_urban_divisions_infographic.py
"""
import textwrap

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

from food_data import (FIG, ITEMS, PSU, RS_PER_USD23, STRATA, TAB, W, d, est, hhsize, qty, rs)

DIVISION_NAMES = {35: "Karachi", 25: "Lahore", 24: "Gujranwala", 21: "Rawalpindi", 23: "Faisalabad", 33: "Hyderabad",
                  27: "Multan", 29: "Bahawalpur", 22: "Sargodha", 28: "Dera Ghazi Khan", 14: "Peshawar", 32: "Sukkur",
                  11: "Malakand", 12: "Hazara", 13: "Mardan", 15: "Kohat", 16: "Bannu", 17: "Dera Ismail Khan",
                  26: "Sahiwal", 31: "Larkana", 34: "Mirpur Khas", 36: "Shaheed Benazirabad", 41: "Quetta", 42: "Zhob",
                  43: "Sibi", 44: "Nasirabad", 45: "Kalat", 46: "Mekran", 47: "Rakhshan", 48: "Loralai", 61: "Islamabad"}
DAYS = 365 / 12
urban = (d.region == "urban").to_numpy()
pop_w = W * hhsize

# ----------------------------------------------------------------------------------------------- the 12 divisions
upop = pd.Series(pop_w[urban], index=d.division[urban]).groupby(level=0).sum().sort_values(ascending=False)
TOP = upop.index[:12].tolist()
SHARE_OF_URBAN = upop.iloc[:12].sum() / upop.sum() * 100
assert set(TOP) <= set(DIVISION_NAMES), TOP
COLS = {DIVISION_NAMES[c]: (urban & (d.division == c).to_numpy()) for c in TOP}
REF = "Urban Pakistan"
COLS_ALL = COLS | {REF: urban}
SMALL = {n for n, m in COLS.items() if m.sum() < 300}               # fewer than 300 sample households: indicative


# ----------------------------------------------------------------------------------------------- estimates
def diff_vs_rest(y, a, b):
    """Difference of household-weighted means, domain a minus domain b, with a 95% CI (Taylor linearisation)."""
    wa, wb = W * a, W * b
    ra, rb = (wa * y).sum() / wa.sum(), (wb * y).sum() / wb.sum()
    z = wa * (y - ra) / wa.sum() - wb * (y - rb) / wb.sum()
    t = pd.DataFrame({"h": STRATA, "j": PSU, "z": z}).groupby(["h", "j"]).z.sum()
    g = t.groupby(level=0)
    n_h = g.transform("size")
    se = np.sqrt((n_h / (n_h - 1) * (t - g.transform("mean")) ** 2)[n_h > 1].sum())
    return ra - rb, ra - rb - 1.96 * se, ra - rb + 1.96 * se


UNIT = {name: (u if u else "$") for name, (_, u) in ITEMS.items()}
rows = []
for name, (_, u) in ITEMS.items():
    y = (qty[name].to_numpy() if u else rs[name].to_numpy() / RS_PER_USD23) / hhsize
    for col, mask in COLS_ALL.items():
        v, lo, hi = est(y, mask)
        row = {"item": name, "unit (per person per month)": UNIT[name], "division": col, "sample_households": int(mask.sum()),
               "amount": v, "amount lo": lo, "amount hi": hi}
        if col != REF:
            dv, dlo, dhi = diff_vs_rest(y, mask, urban & ~mask)
            row.update({"diff vs rest of urban": dv, "diff lo": dlo, "diff hi": dhi, "significant": bool(dlo > 0 or dhi < 0)})
        rows.append(row)
items = pd.DataFrame(rows)

exp_total = d.exp_per_person.to_numpy() * hhsize
upper = (d.cls >= 4).to_numpy()
mk = []
for col, mask in COLS_ALL.items():
    w = W[mask]
    mk.append({"division": col, "sample_households": int(mask.sum()), "sample_psus": int(np.unique(PSU[mask]).size),
               "urban households (m)": w.sum() / 1e6, "urban population (m)": pop_w[mask].sum() / 1e6,
               "persons per household": pop_w[mask].sum() / w.sum(),
               "consumption per capita ($/day)": (w * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23,
               "total consumption ($ bn/year)": (w * exp_total[mask]).sum() * 12 / RS_PER_USD23 / 1e9,
               "% households upper-middle or upper": est(upper, mask)[0] * 100})
market = pd.DataFrame(mk).set_index("division")
items.to_csv(TAB / "urban_divisions_items.csv", index=False, float_format="%.4f")
market.to_csv(TAB / "urban_divisions_market.csv", float_format="%.3f")

pd.set_option("display.width", 250, "display.max_columns", 20, "display.float_format", "{:,.2f}".format)
print(f"12 divisions hold {SHARE_OF_URBAN:.1f}% of the urban population; small samples: {sorted(SMALL)}")
print(market.to_string())
A = items.pivot(index="item", columns="division", values="amount").reindex(index=list(ITEMS), columns=list(COLS_ALL))
S = items[items.division != REF].pivot(index="item", columns="division", values="significant").reindex(index=list(ITEMS), columns=list(COLS))
print(A.to_string())
print("significant cells:", int(S.values.sum()), "of", S.size)

# =============================================================================================== page (A4 portrait)
# Plain bar charts: the same 12 cities in the same order in every chart, value printed on each bar,
# dashed line = urban Pakistan. Market size in blue, consumption in teal.
INK, INK2, GRID, AXIS, NAVY = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b"
MARKET_C, ITEM_C = "#2c5f99", "#1d7766"
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "1 Dec 2026"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 7.2, "text.color": INK, "text.parse_math": False,
                     "pdf.fonttype": 42, "axes.edgecolor": AXIS, "xtick.color": INK2, "ytick.color": INK2})
W_MM, H_MM = 210, 297
fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
fx = lambda mm: mm / W_MM
fy = lambda mm: 1 - mm / H_MM
LEFT, RIGHT = 14, 196
M = market
names = list(COLS)                                           # ordered by urban population, largest first
SHORT_NAME = {"Dera Ghazi Khan": "D.G. Khan"}
label = lambda n: SHORT_NAME.get(n, n)


def text(x, y, s, **kw):
    kw.setdefault("va", "center")
    return fig.text(fx(x), fy(y), s, **kw)


# ---- header
top2 = M.loc[["Karachi", "Lahore"], "urban households (m)"].sum()
text(LEFT, 12, "Pakistan's 12 Largest Urban Markets, 2024-25", fontsize=17, fontweight="bold", color=NAVY)
text(LEFT, 21, "Size and household consumption in the urban areas of the 12 divisions with the largest urban population\n"
     f"({SHARE_OF_URBAN:.0f}% of urban Pakistan). Each bar is one division's urban area; the dashed line is the urban "
     "Pakistan average.", fontsize=8, color=INK2, linespacing=1.45)
pcc_rank = M.loc[names, "consumption per capita ($/day)"].sort_values(ascending=False).index.tolist()
wheat_rank = A.loc["Wheat & flour", names].sort_values(ascending=False).index.tolist()
ghee_top, pmilk_top = A.loc["Vegetable ghee", names].idxmax(), A.loc["Milk, packaged", names].idxmax()
oil_top, eat_top = A.loc["Cooking oil", names].idxmax(), A.loc["Eating out & takeaway", names].idxmax()
assert oil_top == eat_top and ghee_top == pmilk_top           # the sentences below name one city for each pair
messages = [
    f"Karachi and Lahore are the largest markets, with {top2:.1f} million households.",
    f"{', '.join(pcc_rank[:3])} and {pcc_rank[3]} spend the most per person.",
    f"{oil_top} leads on cooking oil and eating out; {ghee_top} on vegetable ghee and packaged milk.",
    f"{', '.join(label(x) for x in wheat_rank[:2])} and {label(wheat_rank[2])} eat the most wheat.",
]
for i, msg in enumerate(messages):
    fig.add_artist(plt.Rectangle((fx(LEFT), fy(30.4 + i * 5.2)), fx(1.6), 1.6 / H_MM, facecolor=NAVY, edgecolor="none"))
    text(LEFT + 4, 29.6 + i * 5.2, msg, fontsize=9.2, fontweight="bold")
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(51)] * 2, color=NAVY, lw=1.1))

# ---- panels: (title, values per city, urban average, unit, colour, number format)
def item_vals(it):
    return A.loc[it, names].to_numpy(float), A.loc[it, REF]


PANELS = [
    [("Households", M.loc[names, "urban households (m)"].to_numpy(), None, "million", MARKET_C, "{:.2f}"),
     ("Spending per person", M.loc[names, "consumption per capita ($/day)"].to_numpy(),
      M.loc[REF, "consumption per capita ($/day)"], "$ a day", MARKET_C, "${:.2f}"),
     ("Eating out & takeaway", *item_vals("Eating out & takeaway"), "$ per person a month", ITEM_C, "${:.1f}")],
    [("Wheat & flour", *item_vals("Wheat & flour"), "kg per person a month", ITEM_C, "{:.1f}"),
     ("Cooking oil", *item_vals("Cooking oil"), "litres per person a month", ITEM_C, "{:.2f}"),
     ("Vegetable ghee", *item_vals("Vegetable ghee"), "kg per person a month", ITEM_C, "{:.2f}")],
    [("Fresh milk", *item_vals("Milk, fresh"), "litres per person a month", ITEM_C, "{:.1f}"),
     ("Packaged milk", *item_vals("Milk, packaged"), "litres per person a month", ITEM_C, "{:.2f}"),
     ("Cold drinks", *item_vals("Cold drinks"), "litres per person a month", ITEM_C, "{:.2f}")],
    [("Meat (beef, mutton, chicken)", *item_vals("Meat (beef, mutton, chicken)"), "kg per person a month", ITEM_C, "{:.2f}"),
     ("Eggs", *item_vals("Eggs"), "eggs per person a month", ITEM_C, "{:.1f}"),
     ("Fresh fruit", *item_vals("Fresh fruit"), "$ per person a month", ITEM_C, "${:.2f}")],
]
NAME_R = 44                                                    # right edge of the city-name / province column
PX0, PW, PGAP = 47, 46.5, 4.3
# province of each division, from the first digit of the division code (1 KP, 2 Punjab, 3 Sindh, 4 Balochistan, 6 Islamabad)
PROV_NAME = {1: "KP", 2: "Punjab", 3: "Sindh", 4: "Balochistan", 6: "Islamabad"}
CODE_OF = {v: k for k, v in DIVISION_NAMES.items()}
PROVINCE = {nm: PROV_NAME[CODE_OF[nm] // 10] for nm in names}
ROW_TOP = [55, 109.5, 164, 218.5]
PANEL_H = 44
n = len(names)
for r, row in enumerate(PANELS):
    top = ROW_TOP[r]
    bar_top = top + 9
    step = PANEL_H / n
    for i, nm in enumerate(names):                             # city name (left) and province (right), once per row
        small = nm in SMALL
        yy = bar_top + (i + 0.6) / (n + 1.0) * PANEL_H
        city = label(nm) + ("*" if small else "")
        style = "italic" if small else "normal"
        if r == 0:                                             # first row: city on the left, province beside the bars
            text(LEFT, yy, city, fontsize=7.3, fontweight="bold", fontstyle=style)
            text(NAME_R, yy, PROVINCE[nm], ha="right", fontsize=6.2, color=INK2)
        else:                                                  # other rows: city right next to the bars, no gap
            text(NAME_R, yy, city, ha="right", fontsize=7.3, fontweight="bold", fontstyle=style)
    for k, (title, vals, avg, unit, col, f) in enumerate(row):
        x0 = PX0 + k * (PW + PGAP)
        text(x0, top + 1.5, title, fontsize=8.4, fontweight="bold", color=NAVY)
        text(x0, top + 5.2, unit, fontsize=6.6, color=INK2)
        ax = fig.add_axes([fx(x0), fy(bar_top + PANEL_H), fx(PW), PANEL_H / H_MM])
        xmax = max(vals.max(), avg or 0) * 1.32
        for i, (nm, v) in enumerate(zip(names, vals)):
            ax.barh(i, v, 0.68, color=col, alpha=0.45 if nm in SMALL else 1.0, edgecolor="none")
            txt = "<0.01" if f == "{:.2f}" and v < 0.005 else f.format(v)
            ax.text(v + xmax * 0.015, i, txt, va="center", ha="left", fontsize=6.6, color=INK, zorder=5,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.4))      # keeps the value readable over the line
        if avg is not None:
            ax.axvline(avg, color=INK, lw=0.8, ls=(0, (3, 2)), zorder=3)
            ax.text(avg, n - 0.35, f"avg {f.format(avg)}", ha="center", va="top", fontsize=6.2, color=INK,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
        ax.set_xlim(0, xmax); ax.set_ylim(n - 0.5 + 0.9, -0.6)
        ax.set_xticks([]); ax.set_yticks([])
        for s in ("top", "right", "bottom"):
            ax.spines[s].set_visible(False)
        ax.spines["left"].set_color(AXIS)

# ---- notes
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(274)] * 2, color=AXIS, lw=0.7))
fig.text(fx(LEFT), fy(275.8),
         "Each division's figures cover its urban areas, including smaller towns (the survey has no city code). "
         "*Fewer than 300 households\nsurveyed (lighter bars): indicative only. Amounts are per person, averaged over households "
         "with the survey weights, and include home-\nproduced food. Money in 2023 purchasing-power-parity dollars "
         f"($1 = Rs {RS_PER_USD23:.2f}). Results for all 16 items are available on request.\n"
         "Source: Pakistan Bureau of Statistics, Household Integrated Economic Survey (HIES) 2024-25, 10,960 urban households; "
         "author's calculations.",
         fontsize=6.3, color=INK2, va="top", linespacing=1.45)
name = fig.text(fx(LEFT), fy(290), AUTHOR, fontsize=8.5, fontweight="bold", va="top")
fig.canvas.draw()
fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(290), f", {INSTITUTION}", fontsize=8.5, va="top")
fig.text(fx(RIGHT), fy(290), DATE, fontsize=8.5, va="top", ha="right")
fig.savefig(FIG / "urban_divisions_infographic.pdf")
fig.savefig(FIG / "urban_divisions_infographic.png", dpi=200)
print("wrote", FIG / "urban_divisions_infographic.pdf")

