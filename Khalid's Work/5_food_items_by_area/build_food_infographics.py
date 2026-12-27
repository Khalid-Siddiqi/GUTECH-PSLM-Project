"""Experiment 5, part 2: one infographic and two heatmaps of the 16 Section 6F items (HIES 2024-25).

    1. charts/food_rural_urban_infographic.pdf/.png   A4 infographic: every item, urban compared with rural
    2. charts/food_by_class_heatmap.png               every item by class ($3 / $6 / $10 / $20 a day, 2023 PPP)
    3. charts/food_by_city_heatmap.png                every item in the urban parts of the 10 largest cities' divisions

Measure, so that every item is on the same footing: amount per person per month (household-weighted mean of
household amount / household size). Items with mixed units (fruit, vegetables, eating out) are in 2023 PPP dollars per person.
Unit: the household, weighted by the household weight. Tables with 95% confidence intervals go to tables/.

Run from this folder:  python build_food_infographics.py   (after nothing else; it reads the raw data itself)
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.transforms import blended_transform_factory

import textwrap

from food_data import (CITY_DIVISIONS, CLASS_NAMES, CLASS_RANGES, FIG, ITEMS, PSU, RS_PER_USD23, STRATA, TAB, W, d,
                       est, hhsize, qty, rs)

# ----------------------------------------------------------------------------------------------- measures
SHORT_NAME = {"Meat (beef, mutton, chicken)": "Meat", "Eating out & takeaway": "Eating out & takeaway"}
UNIT = {name: (u if u else "$") for name, (_, u) in ITEMS.items()}          # money in 2023 PPP dollars
UNIT_LABEL = {"kg": "kg", "litres": "litres", "grams": "grams", "number": "eggs", "$": "$ (2023 PPP)"}


def per_person(name):
    """Household amount per person per month: quantity when the item has one unit, 2023 PPP dollars otherwise."""
    _, u = ITEMS[name]
    return (qty[name].to_numpy() if u else rs[name].to_numpy() / RS_PER_USD23) / hhsize


def consumed(name):
    return ((qty[name] > 0) | (rs[name] > 0)).to_numpy()


def diff_est(y, a, b):
    """Difference of household-weighted means (domain a minus domain b) with a 95% CI (Taylor linearisation)."""
    wa, wb = W * a, W * b
    Ra, Rb = (wa * y).sum() / wa.sum(), (wb * y).sum() / wb.sum()
    z = wa * (y - Ra) / wa.sum() - wb * (y - Rb) / wb.sum()
    t = pd.DataFrame({"h": STRATA, "j": PSU, "z": z}).groupby(["h", "j"]).z.sum()
    g = t.groupby(level=0)
    n_h = g.transform("size")
    se = np.sqrt((n_h / (n_h - 1) * (t - g.transform("mean")) ** 2)[n_h > 1].sum())
    diff = Ra - Rb
    return diff, diff - 1.96 * se, diff + 1.96 * se


def table(groups):
    """Every item x every group: amount per person, % of households consuming, with 95% intervals."""
    out = []
    for name in ITEMS:
        y, c = per_person(name), consumed(name)
        for gname, mask in groups.items():
            v, lo, hi = est(y, mask)
            p, plo, phi = est(c, mask)
            out.append({"item": name, "unit (per person per month)": UNIT[name], "group": gname,
                        "sample_households": int(mask.sum()), "sample_psus": int(np.unique(PSU[mask]).size),
                        "amount": v, "amount lo": lo, "amount hi": hi,
                        "% households consuming": p * 100, "% lo": plo * 100, "% hi": phi * 100})
    return pd.DataFrame(out)


rural, urban = (d.region == "rural").to_numpy(), (d.region == "urban").to_numpy()
everyone = np.ones(len(d), bool)

# 1. rural vs urban, with the urban - rural difference and whether it is clear of zero
ru = table({"Rural": rural, "Urban": urban, "Pakistan": everyone})
dif = []
for name in ITEMS:
    y = per_person(name)
    dv, dlo, dhi = diff_est(y, urban, rural)
    r_ = ru[(ru.item == name) & (ru.group == "Rural")].amount.item()
    dif.append({"item": name, "unit (per person per month)": UNIT[name],
                "rural": r_, "urban": r_ + dv, "urban - rural": dv, "diff lo": dlo, "diff hi": dhi,
                "urban vs rural, %": dv / r_ * 100 if r_ > 0 else np.nan, "clear difference": bool(dlo > 0 or dhi < 0),
                "rural % consuming": ru[(ru.item == name) & (ru.group == "Rural")]["% households consuming"].item(),
                "urban % consuming": ru[(ru.item == name) & (ru.group == "Urban")]["% households consuming"].item()})
dif = pd.DataFrame(dif)
ru.to_csv(TAB / "items_rural_urban.csv", index=False, float_format="%.3f")
dif.to_csv(TAB / "items_rural_urban_difference.csv", index=False, float_format="%.3f")

# 2. classes
CLS = {n: (d.cls == k).to_numpy() for k, n in enumerate(CLASS_NAMES, start=1)} | {"All households": everyone}
bycls = table(CLS)
bycls.to_csv(TAB / "items_by_class.csv", index=False, float_format="%.3f")

# 3. cities: urban part of each city's division, then the urban parts of the other 21 divisions
CITY_ORDER = ["Karachi", "Lahore", "Faisalabad", "Rawalpindi", "Gujranwala", "Multan", "Hyderabad", "Peshawar",
              "Quetta", "Islamabad"]
assert set(CITY_ORDER) == set(CITY_DIVISIONS.values())
CITY = {c: (d.city == c).to_numpy() for c in CITY_ORDER + ["Other towns"]} | {"All urban": urban}
bycity = table(CITY)
bycity.to_csv(TAB / "items_by_city.csv", index=False, float_format="%.3f")

N_HH, N_RURAL, N_URBAN = W.sum(), W[rural].sum(), W[urban].sum()
pd.set_option("display.width", 250, "display.max_columns", 30, "display.float_format", "{:,.2f}".format)
print(f"households: {N_HH/1e6:.2f}m, rural {N_RURAL/1e6:.2f}m ({N_RURAL/N_HH*100:.1f}%), urban {N_URBAN/1e6:.2f}m")
print(dif.drop(columns=["unit (per person per month)"]).to_string(index=False))
print(bycls.pivot(index="item", columns="group", values="amount").reindex(index=list(ITEMS), columns=list(CLS)))
print(bycity.pivot(index="item", columns="group", values="amount").reindex(index=list(ITEMS), columns=list(CITY)))
print(bycity.groupby("group")[["sample_households", "sample_psus"]].first().reindex(list(CITY)))

# =============================================================================================== style
INK, INK2, GRID, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b", "#f6f6f3"
RURAL_C, URBAN_C, SAME_C = "#3f8a3a", "#1c5cab", "#b5b4ad"       # validated pair (CVD and normal-vision pass); grey = no clear difference
# heatmaps: diverging around the reference average (grey midpoint), orange = less, blue = more; log scale capped at 1/4 and 4x
DIVERGE = LinearSegmentedColormap.from_list("div", ["#9c3a14", "#e07b4f", "#f6c9b0", "#f0efec", "#bcd5f2", "#5c98df", "#174f96"])
CAP = np.log2(4)
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "30 Nov 2026"
SOURCE = ("Data source: Household Integrated Economic Survey (HIES) 2024-25, Pakistan Bureau of Statistics, Section 6F (household "
          "expenditure, female questionnaire); 30,123 households, weighted by the household weight; excludes AJK and Gilgit-Baltistan.")
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 8, "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": AXIS,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "pdf.fonttype": 42,
    "text.parse_math": False, "figure.facecolor": "white",
})


def text_on(rgba):
    """Ink or white, whichever reads better on a fill (relative luminance)."""
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgba[:3]]
    return INK if 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.25 else "white"


def fmt(v, unit):
    if unit == "$":
        return f"{v:.2f}" if v < 10 else f"{v:.1f}"
    if unit == "grams":
        return f"{v:.0f}"
    if 0 < v < 0.005:
        return "<0.01"
    return f"{v:.2f}" if v < 1 else f"{v:.1f}"


label = lambda name: SHORT_NAME.get(name, name)
unit_word = lambda name: UNIT_LABEL[UNIT[name]]


def sign_author(fig, x_left, x_right, y):
    """Name (bold), affiliation after a comma, date on the right; positions in figure fractions."""
    name = fig.text(x_left, y, AUTHOR, fontsize=8.5, fontweight="bold", color=INK, va="top")
    fig.canvas.draw()
    fig.text(name.get_window_extent().x1 / fig.bbox.width, y, f", {INSTITUTION}", fontsize=8.5, color=INK, va="top")
    fig.text(x_right, y, DATE, fontsize=8.5, color=INK, va="top", ha="right")


# =============================================================================================== 1. A4 infographic: rural vs urban
fig = plt.figure(figsize=(8.27, 11.69))
fx = lambda mm: mm / 210
fy = lambda mm: 1 - mm / 297
LEFT, RIGHT = 16, 194
panel = lambda l, t, w, h: fig.add_axes([fx(l), fy(t + h), fx(w), h / 297])


def rule(y_mm, lw=0.6, color=AXIS):
    fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(y_mm)] * 2, color=color, lw=lw))


D = dif.set_index("item")
pct_ = lambda n: D.loc[n, "urban vs rural, %"]
fig.text(0.5, fy(11), "Rural and Urban Pakistan: What Households Eat and Drink, 2024-25",
         ha="center", va="top", fontsize=14, fontweight="bold", color=NAVY)
fig.text(fx(LEFT), fy(21),
         f"Urban households eat {-pct_('Wheat & flour'):.0f}% less wheat and {-pct_('Sugar'):.0f}% less sugar per person than rural "
         f"households, and use {-pct_('Vegetable ghee'):.0f}% less\nvegetable ghee. They eat {pct_('Meat (beef, mutton, chicken)'):.0f}% "
         f"more meat, {pct_('Eggs'):.0f}% more eggs and {pct_('Fresh fruit'):.0f}% more fruit, use almost three times as much\n"
         f"cooking oil and spend more than twice as much on eating out. Fresh milk and tea are the same in villages and cities.",
         fontsize=9.6, fontweight="bold", fontstyle="italic", va="top", linespacing=1.45)
fig.text(fx(LEFT), fy(39.5),
         "Every amount is per person per month: the household's amount divided by its size, averaged over households with the "
         "household weight.\nMoney (fruit, vegetables, eating out) is in 2023 purchasing-power-parity (PPP) dollars: "
         f"$1 = Rs {RS_PER_USD23:.2f} in 2024-25 prices.",
         fontsize=7.4, color=INK2, va="top", linespacing=1.45)
rule(50, lw=1.2, color=NAVY)

# ---- tiles
r_eat, u_eat = D.loc["Eating out & takeaway", ["rural", "urban"]]
tiles = [(f"{N_RURAL/1e6:.1f} million", f"rural households\n({N_RURAL/N_HH*100:.0f}% of all households)", RURAL_C),
         (f"{N_URBAN/1e6:.1f} million", f"urban households\n({N_URBAN/N_HH*100:.0f}% of all households)", URBAN_C),
         (f"{D.loc['Wheat & flour', 'rural']:.1f} vs {D.loc['Wheat & flour', 'urban']:.1f} kg",
          "wheat & flour per person a month,\nrural vs urban", NAVY),
         (f"${r_eat:.2f} vs ${u_eat:.2f}", "eating out per person a month,\nrural vs urban", NAVY)]
gap = 4
tw = (RIGHT - LEFT - 3 * gap) / 4
for i, (big, small, col) in enumerate(tiles):
    x0 = LEFT + i * (tw + gap)
    fig.add_artist(plt.Rectangle((fx(x0), fy(77)), fx(tw), 22 / 297, facecolor=PANEL, edgecolor="none"))
    fig.add_artist(plt.Rectangle((fx(x0), fy(77)), fx(1.2), 22 / 297, facecolor=col, edgecolor="none"))
    fig.text(fx(x0 + 4), fy(59), big, fontsize=12.5, fontweight="bold", color=col, va="top")
    fig.text(fx(x0 + 4), fy(66.5), small, fontsize=7.2, color=INK2, va="top", linespacing=1.35)

# ---- main graph: every item, urban compared with rural
fig.text(fx(LEFT), fy(84), "Every item: how much more or less urban households consume than rural households",
         fontsize=10.5, fontweight="bold", color=NAVY, va="top")
fig.text(fx(LEFT), fy(89.5), "Per person per month. Bar = urban compared with rural. Blue: urban households consume more; green: "
         "rural consume more; grey: no clear difference.", fontsize=7.2, color=INK2, va="top")
srt = dif.sort_values("urban vs rural, %", ascending=False).reset_index(drop=True)
n = len(srt)
TOP_MM, ROW_MM = 103, 5.6
XMIN, XMAX, CLIP = -60, 262, 225
BAR_L = 102
ax = panel(BAR_L, TOP_MM - ROW_MM / 2, RIGHT - BAR_L, n * ROW_MM)
ax.set_xlim(XMIN, XMAX); ax.set_ylim(n - 0.5, -0.5)
for i, r in srt.iterrows():
    v = r["urban vs rural, %"]
    col = SAME_C if not r["clear difference"] else (URBAN_C if v > 0 else RURAL_C)
    w = min(v, CLIP)
    ax.barh(i, w, 0.62, color=col, edgecolor="none")
    txt = f"{v:+.0f}%".replace("-", "−")
    if v > CLIP:                                             # clipped bar: a break mark and the true value
        ax.plot([CLIP - 12, CLIP - 6], [i + 0.4, i - 0.4], color="white", lw=2.4)
        ax.text(CLIP + 4, i, txt, va="center", ha="left", fontsize=7.6, fontweight="bold")
    elif not r["clear difference"]:
        ax.text(max(w, 0) + 4, i, f"{txt}  about the same", va="center", ha="left", fontsize=7.2, color=INK2)
    else:
        ax.text(w + (4 if v > 0 else -4), i, txt, va="center", ha="left" if v > 0 else "right", fontsize=7.6, fontweight="bold")
ax.axvline(0, color=INK2, lw=0.8)
ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_xticks([-50, 0, 50, 100, 150, 200], ["−50%", "0", "+50%", "+100%", "+150%", "+200%"], fontsize=7)
ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True); ax.patch.set_alpha(0)
ax.text(-4, -0.75, "← rural more", ha="right", va="bottom", fontsize=7.2, color=RURAL_C, fontweight="bold")
ax.text(4, -0.75, "urban more →", ha="left", va="bottom", fontsize=7.2, color=URBAN_C, fontweight="bold")
# table columns to the left of the bars
COL_ITEM, COL_UNIT, COL_R, COL_U = LEFT, 52, 82, 97
y_mm = lambda i: TOP_MM + i * ROW_MM
for x, lab, col, ha in [(COL_ITEM, "Item", INK2, "left"), (COL_UNIT, "Unit", INK2, "left"),
                        (COL_R, "Rural", RURAL_C, "right"), (COL_U, "Urban", URBAN_C, "right")]:
    fig.text(fx(x), fy(TOP_MM - 6.8), lab, fontsize=7.6, fontweight="bold", color=col, va="center", ha=ha)
for i, r in srt.iterrows():
    if i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT - 1.5), fy(y_mm(i) + ROW_MM / 2)), fx(RIGHT - LEFT + 3), ROW_MM / 297,
                                     facecolor=PANEL, edgecolor="none", zorder=-1))
    u = UNIT[r["item"]]
    fig.text(fx(COL_ITEM), fy(y_mm(i)), label(r["item"]), fontsize=8, va="center", fontweight="bold")
    fig.text(fx(COL_UNIT), fy(y_mm(i)), unit_word(r["item"]), fontsize=7.4, color=INK2, va="center")
    fig.text(fx(COL_R), fy(y_mm(i)), fmt(r["rural"], u), fontsize=8, va="center", ha="right")
    fig.text(fx(COL_U), fy(y_mm(i)), fmt(r["urban"], u), fontsize=8, va="center", ha="right")

# ---- lower left: share of households using the item
LOW = 204
fig.text(fx(LEFT), fy(LOW), "How many households use it", fontsize=10.5, fontweight="bold", color=NAVY, va="top")
fig.text(fx(LEFT), fy(LOW + 5.5), "% of households that consumed the item\n(meat, eggs, cold drinks: last 14 days; others: last month)",
         fontsize=7, color=INK2, va="top", linespacing=1.35)
REACH = ["Vegetable ghee", "Cooking oil", "Eating out & takeaway", "Eggs", "Meat (beef, mutton, chicken)", "Cold drinks"]
ax = panel(LEFT + 30, LOW + 17, 58, 34)
yy = np.arange(len(REACH))
rv, uv = D.loc[REACH, "rural % consuming"].to_numpy(), D.loc[REACH, "urban % consuming"].to_numpy()
ax.barh(yy - 0.19, rv, 0.36, color=RURAL_C, edgecolor="white", linewidth=0.8, label="Rural")
ax.barh(yy + 0.19, uv, 0.36, color=URBAN_C, edgecolor="white", linewidth=0.8, label="Urban")
for k in range(len(REACH)):
    ax.text(rv[k] + 1.5, yy[k] - 0.19, f"{rv[k]:.0f}%", va="center", fontsize=6.8)
    ax.text(uv[k] + 1.5, yy[k] + 0.19, f"{uv[k]:.0f}%", va="center", fontsize=6.8)
ax.set_yticks(yy, [label(x) for x in REACH], fontsize=7.4); ax.set_ylim(len(REACH) - 0.5, -0.5)
ax.set_xlim(0, 112); ax.set_xticks([]); ax.spines["bottom"].set_visible(False); ax.spines["left"].set_visible(False)
ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=7, handlelength=1, handletextpad=0.4)

# ---- lower right: what it shows
fig.text(fx(114), fy(LOW), "What it shows", fontsize=10.5, fontweight="bold", color=NAVY, va="top")
points = [
    ("Village diets are heavier in staples.", f"Rural people eat {D.loc['Wheat & flour','rural']:.1f} kg of wheat and "
     f"{D.loc['Sugar','rural']:.1f} kg of sugar a month, against {D.loc['Wheat & flour','urban']:.1f} and "
     f"{D.loc['Sugar','urban']:.1f} kg in towns and cities."),
    ("Cooking oil is replacing ghee in cities.", f"{D.loc['Vegetable ghee','rural % consuming']:.0f}% of rural households use "
     f"vegetable ghee and {D.loc['Cooking oil','rural % consuming']:.0f}% cooking oil; in towns and cities "
     f"{D.loc['Vegetable ghee','urban % consuming']:.0f}% and {D.loc['Cooking oil','urban % consuming']:.0f}%."),
    ("More protein, fruit and food from outside in cities,", "partly because urban households are richer: at the same "
     "income, meat is equal (Experiment 5, middle-class comparison)."),
]
yt = LOW + 10
for head, body in points:
    fig.text(fx(114), fy(yt), "▪ " + head, fontsize=7.6, fontweight="bold", va="top")
    wrapped = "\n".join(textwrap.wrap(body, 66))
    fig.text(fx(117), fy(yt + 4), wrapped, fontsize=7.1, color=INK2, va="top", linespacing=1.35)
    yt += 7 + 3.4 * (wrapped.count("\n") + 1)

# ---- footer
rule(263)
fig.text(fx(LEFT), fy(265), "\n".join(textwrap.wrap(SOURCE, 175)) + "\n"
         "Quantities include own produce, wages in kind and gifts. Meat: beef, mutton and chicken. Sugar: desi and milled, without gur; "
         "pulses without whole gram (as PBS Table 3.7.C).\nMeat, eggs, milk, fruit, vegetables, sugar, cold drinks and bottled water are "
         "asked for the last 14 days and converted to a month (× 2.17). Differences are tested with the\nsurvey design (strata and "
         "PSUs); grey = 95% interval includes zero. Bottled water: +763% from a very small base (2% of urban households buy it).",
         fontsize=6.0, color=INK2, va="top", linespacing=1.45)
sign_author(fig, fx(LEFT), fx(RIGHT), fy(287))
fig.savefig(FIG / "food_rural_urban_infographic.pdf")
fig.savefig(FIG / "food_rural_urban_infographic.png", dpi=200)
plt.close(fig)


# =============================================================================================== 2 and 3. heatmaps
ROW_GROUPS = [("Staples", ["Wheat & flour", "Rice", "Pulses", "Sugar", "Tea", "Vegetable ghee", "Cooking oil"]),
              ("Milk, meat and eggs", ["Milk, fresh", "Milk, packaged", "Meat (beef, mutton, chicken)", "Eggs"]),
              ("Fruit and vegetables", ["Fresh fruit", "Vegetables"]),
              ("Drinks and food outside", ["Cold drinks", "Bottled water", "Eating out & takeaway"])]
assert sorted(sum((g for _, g in ROW_GROUPS), [])) == sorted(ITEMS)


def heatmap(tab, cols, col_labels, ref, title, subtitle, notes, fname, extra=None, extra_head="", flag=()):
    """Rows = items (grouped), columns = groups; cell = amount per person; colour = amount / reference column (log scale)."""
    M = tab.pivot(index="item", columns="group", values="amount")
    rows, heads, y = [], [], 0.0
    for gname, items in ROW_GROUPS:
        heads.append((gname, y)); y += 0.85
        for it in items:
            rows.append((it, y)); y += 1
        y += 0.3
    ncol = len(cols)
    xpos = [c + (0.3 if g == ref else 0) for c, g in enumerate(cols)]          # small gap before the reference column
    right = xpos[-1] + 0.5 + (1.5 if extra else 0)
    fig = plt.figure(figsize=(11.69, 8.27))
    ax = fig.add_axes([0.2, 0.135, 0.77, 0.68])
    for it, yy in rows:
        refv = M.loc[it, ref]
        for x, g in zip(xpos, cols):
            v = M.loc[it, g]
            lr = np.clip(np.log2(v / refv), -CAP, CAP) if v > 0 else -CAP
            rgba = DIVERGE(0.5 + lr / (2 * CAP))
            ax.add_patch(plt.Rectangle((x - 0.5, yy - 0.5), 1, 1, facecolor=rgba, edgecolor="white", lw=1.6))
            ax.text(x, yy, fmt(v, UNIT[it]), ha="center", va="center", fontsize=8.6, color=text_on(rgba),
                    fontweight="bold" if g == ref else "normal")
        ax.text(-0.6, yy - 0.15, label(it), ha="right", va="center", fontsize=9, fontweight="bold")
        ax.text(-0.6, yy + 0.3, unit_word(it), ha="right", va="center", fontsize=6.8, color=INK2)
        if extra:
            ax.text(xpos[-1] + 0.85, yy, extra(it), ha="left", va="center", fontsize=9, fontweight="bold", color=NAVY)
    ax.set_xlim(-0.5, right); ax.set_ylim(y - 0.3, -0.5)
    # group headings start at the page margin (figure coordinates across, data coordinates down)
    across = blended_transform_factory(fig.transFigure, ax.transData)
    x_end = fig.transFigure.inverted().transform(ax.transData.transform((xpos[-1] + 0.5, 0)))[0]
    for gname, yy in heads:
        ax.text(0.03, yy, gname.upper(), transform=across, ha="left", va="center", fontsize=7.4, fontweight="bold", color=INK2)
        ax.plot([0.03, x_end], [yy + 0.32] * 2, transform=across, color=AXIS, lw=0.6, clip_on=False)
    ax.set_yticks([]); ax.xaxis.tick_top()
    ax.set_xticks(xpos, col_labels, fontsize=8.2)
    for lab, g in zip(ax.get_xticklabels(), cols):
        if g == ref:
            lab.set_fontweight("bold"); lab.set_color(INK)
        if g in flag:
            lab.set_fontstyle("italic")
    if extra:
        ax.text(xpos[-1] + 0.85, -0.62, extra_head, ha="left", va="bottom", fontsize=8.2, fontweight="bold", color=NAVY)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.text(0.03, 0.965, title, fontsize=15, fontweight="bold", color=NAVY, va="top")
    fig.text(0.03, 0.925, subtitle, fontsize=8.8, color=INK2, va="top", linespacing=1.45)
    # colour key
    kx = fig.add_axes([0.70, 0.915, 0.27, 0.014])
    kx.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap=DIVERGE, extent=(-CAP, CAP, 0, 1))
    kx.set_yticks([])
    kx.set_xticks(np.log2([0.25, 0.5, 1, 2, 4]), ["¼ or less", "half", "same", "double", "4× or more"], fontsize=7)
    for s in kx.spines.values():
        s.set_visible(False)
    kx.set_title(f"Colour = amount compared with {ref.lower()}", fontsize=7.6, color=INK2, loc="left", pad=3)
    fig.text(0.03, 0.082, notes + "\n" + SOURCE, fontsize=7, color=INK2, va="top", linespacing=1.5)
    sign_author(fig, 0.03, 0.97, 0.03)
    fig.savefig(FIG / fname, dpi=200, facecolor="white")
    plt.close(fig)


C = bycls.pivot(index="item", columns="group", values="amount")
ratio = lambda it: C.loc[it, "Upper"] / C.loc[it, "Lower"]
heatmap(bycls, CLASS_NAMES + ["All households"],
        [n.replace("-", "-\n") + "\n" + r if "-" in n else n + "\n\n" + r for n, r in zip(CLASS_NAMES, CLASS_RANGES)]
        + ["All\nhouseholds\n"],
        "All households",
        "What each class eats and drinks, 2024-25",
        "Amount per person per month, by class: household spending per person per day\n"
        f"in 2023 PPP dollars ($1 = Rs {RS_PER_USD23:.2f}). Read across a row: orange = less than the average household,\n"
        "blue = more. Right-hand column: how many times the lower class's amount the upper class consumes.",
        f"Fruit, vegetables and eating out in 2023 PPP dollars ($1 = Rs {RS_PER_USD23:.2f}). Quantities include own produce, wages in kind and gifts. Sugar without gur; "
        "pulses without whole gram; meat = beef, mutton and chicken.",
        "food_by_class_heatmap.png",
        extra=lambda it: ("lower ≈ 0" if C.loc[it, "Lower"] < 0.005 else f"×{ratio(it):.0f}" if ratio(it) >= 10
                          else f"×{ratio(it):.1f}"), extra_head="Upper ÷\nLower")

nc = bycity.groupby("group").sample_households.first()
city_cols = CITY_ORDER + ["Other towns", "All urban"]
heatmap(bycity, city_cols,
        [f"{c}{'*' if c == 'Islamabad' else ''}\n\nn={nc[c]:,}" for c in CITY_ORDER]
        + [f"Other\ntowns\nn={nc['Other towns']:,}", f"All\nurban\nn={nc['All urban']:,}"],
        "All urban",
        "What city households eat and drink: Pakistan's 10 largest cities, 2024-25",
        "Amount per person per month, urban households only (n = sample households).\n"
        "Read across a row: orange = less than the average urban household, blue = more.",
        "Cities: HIES has no city code, so each city is the urban part of its division, which also includes the division's "
        "smaller towns (e.g. Gujranwala includes Sialkot and Gujrat).\nOther towns = urban parts of the other 21 divisions. "
        f"*Islamabad: only {nc['Islamabad']} sample households in 8 PSUs, treat as indicative. Fruit, vegetables and eating out in 2023 PPP dollars.",
        "food_by_city_heatmap.png", flag=("Islamabad",))
print("charts written to", FIG)
