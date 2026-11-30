"""Experiment 4, part 2: one-page A4 infographic of meat and fish consumption in all 31 divisions (HIES 2024-25).

Reads the tables written by consumption_items_geography.py (run that first). Same layout as the Experiment 5
rural-urban infographic: a row per division with its numbers on the left and a bar on the right.

Unit: the household, weighted by the household weight. Per-person amounts are household-weighted means of
(household kg / household size). Divisions with < 300 sample households or < 25 PSUs are marked * and in italics.

Run from this folder:  python build_meat_division_infographic.py
"""
import textwrap
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
TAB, FIG = HERE / "tables", HERE / "charts"

div = pd.read_csv(TAB / "by_division.csv")
prov = pd.read_csv(TAB / "by_province.csv").set_index("group")
PK = prov.loc["Pakistan"]
KG = "meat & fish kg/person/month"
TYPES = ["Chicken", "Beef", "Mutton", "Fish"]                      # other poultry (27 households) is in the total only
SMALL = "small sample (<300 households or <25 PSUs)"
USD = "meat & fish $/household/month (2023 PPP)"                  # money is shown in 2023 PPP dollars
RS_PER_USD23 = (prov["meat & fish Rs/household/month"] / prov[USD]).iloc[0]
div = div.sort_values(KG, ascending=False).reset_index(drop=True)
div["clear"] = (div["meat kg lo"] > PK[KG]) | (div["meat kg hi"] < PK[KG])   # 95% interval excludes the national average
PROV_SHORT = {"Punjab": "Punjab", "Sindh": "Sindh", "Khyber Pakhtunkhwa": "KP", "Balochistan": "Balochistan",
              "Islamabad": "Islamabad"}
big = div[~div[SMALL]]
hi, lo = big.iloc[0], big.iloc[-1]
fish_first = div[div["fish kg/person/month"] > div["chicken kg/person/month"]].group.tolist()
assert fish_first == ["Mekran"], fish_first                       # the headline below says so
print(div[["group", KG, "meat kg lo", "meat kg hi", "clear", SMALL]].to_string())

# =============================================================================================== style
INK, INK2, GRID, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b", "#f6f6f3"
MEAT_COLORS = {"Chicken": "#eda100", "Beef": "#52514e", "Mutton": "#6250d6", "Fish": "#008300"}   # validated in Experiment 4
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "30 Nov 2026"
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 8, "text.color": INK, "axes.edgecolor": AXIS,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False, "pdf.fonttype": 42,
    "text.parse_math": False,
})
fig = plt.figure(figsize=(8.27, 11.69))
fx = lambda mm: mm / 210
fy = lambda mm: 1 - mm / 297
LEFT, RIGHT = 16, 194
panel = lambda l, t, w, h: fig.add_axes([fx(l), fy(t + h), fx(w), h / 297])


def rule(y_mm, lw=0.6, color=AXIS):
    fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(y_mm)] * 2, color=color, lw=lw))


# ---- header
fig.text(0.5, fy(11), "Meat and Fish Consumption across Pakistan's 31 Divisions, 2024-25", ha="center", va="top", fontsize=14,
         fontweight="bold", color=NAVY)
fig.text(fx(LEFT), fy(20),
         f"Meat consumption varies {hi[KG]/lo[KG]:.0f}-fold across Pakistan: from {hi[KG]:.2f} kg per person a month in {hi.group}\n"
         f"to {lo[KG]:.2f} kg in {lo.group} (national average {PK[KG]:.2f} kg); {PK['% ate meat (14 days)']:.0f}% of households "
         "ate meat in the last two weeks.\nChicken is the main meat everywhere except coastal Mekran (fish); beef is strongest "
         "in KP and Karachi.",
         fontsize=9.6, fontweight="bold", fontstyle="italic", va="top", linespacing=1.45)
fig.text(fx(LEFT), fy(37.5),
         "All amounts are per person per month, from the Pakistan Bureau of Statistics' household survey of 30,123 households "
         "(HIES 2024-25).\nDivisions are ranked from most to least meat eaten.",
         fontsize=7.4, color=INK2, va="top", linespacing=1.45)
rule(47, lw=1.2, color=NAVY)

# ---- tiles
tiles = [(f"{PK[KG]:.2f} kg", "meat & fish per person a month,\nPakistan", NAVY),
         (f"{PK['% ate meat (14 days)']:.0f}%", "of households ate meat\nin the last two weeks", NAVY),
         (f"{hi[KG]:.2f} kg", f"highest: {hi.group}\n(Mekran {div.loc[div.group=='Mekran', KG].item():.2f} kg, small sample)", NAVY),
         (f"{lo[KG]:.2f} kg", f"lowest: {lo.group}; only {lo['% ate meat (14 days)']:.0f}%\nof households ate meat", NAVY)]
gap = 4
tw = (RIGHT - LEFT - 3 * gap) / 4
for i, (bigt, small, col) in enumerate(tiles):
    x0 = LEFT + i * (tw + gap)
    fig.add_artist(plt.Rectangle((fx(x0), fy(70)), fx(tw), 19 / 297, facecolor=PANEL, edgecolor="none"))
    fig.add_artist(plt.Rectangle((fx(x0), fy(70)), fx(1.2), 19 / 297, facecolor=col, edgecolor="none"))
    fig.text(fx(x0 + 4), fy(54), bigt, fontsize=12.5, fontweight="bold", color=col, va="top")
    fig.text(fx(x0 + 4), fy(61), small, fontsize=6.9, color=INK2, va="top", linespacing=1.35)

# ---- main graph
fig.text(fx(LEFT), fy(76), "Every division: meat and fish eaten per person per month",
         fontsize=10.5, fontweight="bold", color=NAVY, va="top")
fig.text(fx(LEFT), fy(81.5), "Bar = kg per person per month, split by type; dashed line = Pakistan average. "
         "Bold total = clearly above or below the average, beyond survey error.", fontsize=7.2, color=INK2, va="top")
n = len(div)
TOP_MM, ROW_MM = 94, 4.3
BAR_L = 112
ax = panel(BAR_L, TOP_MM - ROW_MM / 2, RIGHT - BAR_L, n * ROW_MM)
ax.set_xlim(0, 1.32); ax.set_ylim(n - 0.5, -0.5)
for i, r in div.iterrows():
    left = 0
    for t in TYPES:
        v = r[f"{t.lower()} kg/person/month"]
        ax.barh(i, v, 0.68, left=left, color=MEAT_COLORS[t], edgecolor="white", linewidth=0.6)
        left += v
    ax.text(r[KG] + 0.015, i, f"{r[KG]:.2f}", va="center", ha="left", fontsize=7.2, zorder=5,
            fontweight="bold" if r["clear"] else "normal", color=INK if r["clear"] else INK2,
            bbox=dict(facecolor=PANEL if i % 2 == 0 else "white", edgecolor="none", pad=0.8))   # breaks the average line
ax.axvline(PK[KG], color=INK, lw=0.9, ls=(0, (3, 2)), zorder=4)
ax.text(PK[KG], -0.75, f"Pakistan {PK[KG]:.2f}", ha="center", va="bottom", fontsize=7, fontweight="bold")
ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0, 1.25], ["0", "0.25", "0.50", "0.75", "1.00", "1.25 kg"], fontsize=7)
ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True); ax.patch.set_alpha(0)
ax.legend([plt.Rectangle((0, 0), 1, 1, color=MEAT_COLORS[t]) for t in TYPES], TYPES, loc="upper center",
          bbox_to_anchor=(0.5, -0.045), ncol=4, fontsize=7.2, handlelength=1, handletextpad=0.4, columnspacing=1.4)

# table columns to the left of the bars
COL_DIV, COL_PROV, COL_HH, COL_ATE, COL_RS = LEFT, 50, 82, 96, 110
y_mm = lambda i: TOP_MM + i * ROW_MM
for x, lab, ha in [(COL_DIV, "Division", "left"), (COL_PROV, "Province", "left"), (COL_HH, "Households\n(million)", "right"),
                   (COL_ATE, "Ate meat\n(2 weeks)", "right"), (COL_RS, "Spend per\nhousehold", "right")]:
    fig.text(fx(x), fy(TOP_MM - 5.6), lab, fontsize=6.9, fontweight="bold", color=INK2, va="center", ha=ha, linespacing=1.2)
for i, r in div.iterrows():
    if i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT - 1.5), fy(y_mm(i) + ROW_MM / 2)), fx(RIGHT - LEFT + 3), ROW_MM / 297,
                                     facecolor=PANEL, edgecolor="none", zorder=-1))
    small = bool(r[SMALL])
    fig.text(fx(COL_DIV), fy(y_mm(i)), r.group + ("*" if small else ""), fontsize=7.6, va="center", fontweight="bold",
             fontstyle="italic" if small else "normal")
    fig.text(fx(COL_PROV), fy(y_mm(i)), PROV_SHORT[r.province], fontsize=7.2, color=INK2, va="center")
    fig.text(fx(COL_HH), fy(y_mm(i)), f"{r.households_m:.2f}", fontsize=7.4, va="center", ha="right")
    fig.text(fx(COL_ATE), fy(y_mm(i)), f"{r['% ate meat (14 days)']:.0f}%", fontsize=7.4, va="center", ha="right")
    fig.text(fx(COL_RS), fy(y_mm(i)), f"${r[USD]:.0f}", fontsize=7.4, va="center", ha="right")

# ---- what it shows
END = TOP_MM + n * ROW_MM + 10.5
fig.text(fx(LEFT), fy(END), "Key takeaways", fontsize=10.5, fontweight="bold", color=NAVY, va="top")
kp5 = div[div.group.isin(["Peshawar", "Mardan", "Malakand", "Kohat", "Hazara"])]
fish_share = (div["fish kg/person/month"] / div[KG])[div.group.isin(["Mekran", "Hyderabad", "Kalat", "Larkana"])]
assert (fish_share >= 0.33).all(), fish_share                    # "a third or more" below
points = [
    ("1. The big cities eat the most.", f"Karachi, Islamabad and Rawalpindi are all above 0.9 kg per person a month. "
     f"Lahore ({div.loc[div.group=='Lahore', KG].item():.2f} kg) is close to the national average."),
    ("2. Southern Punjab and interior Sindh eat the least.", "Mirpur Khas, Dera Ghazi Khan, Sukkur, Sahiwal and Multan are "
     f"all below 0.51 kg, mostly chicken. In Mirpur Khas only {lo['% ate meat (14 days)']:.0f}% of households ate any meat."),
    ("3. Tastes are regional.", f"Most of KP eats 1.5–2 times the national amount of beef ({kp5['beef kg/person/month'].min():.2f}–"
     f"{kp5['beef kg/person/month'].max():.2f} vs {PK['beef kg/person/month']:.2f} kg). Fish is a third or more of all meat in "
     "Mekran, Hyderabad, Kalat and Larkana."),
]
col_w = (RIGHT - LEFT - 8) / 3
for k, (head, body) in enumerate(points):
    x0 = LEFT + k * (col_w + 4)
    fig.text(fx(x0), fy(END + 6.5), "\n".join(textwrap.wrap(head, 42)), fontsize=7.4, fontweight="bold", va="top",
             linespacing=1.3)
    nh = len(textwrap.wrap(head, 42))
    fig.text(fx(x0), fy(END + 6.5 + 3.4 * nh), "\n".join(textwrap.wrap(body, 48)), fontsize=7, color=INK2, va="top",
             linespacing=1.3)

# ---- census cross-check (numbers from ../0_household_master/districts_vs_census_2023.py)
chk = pd.read_csv(HERE.parent / "0_household_master" / "tables" / "divisions_hies_vs_census_2023.csv")
ratio = chk["hies / census, households"]
within = int(((ratio >= 0.85) & (ratio <= 1.15)).sum())
outside = chk[(ratio < 0.85) | (ratio > 1.15)].sort_values("hies / census, households")
out_names = ", ".join(outside.census_division.str.replace(" DIVISION", "").str.title().tolist()[:-1]) + " and " + \
    outside.census_division.str.replace(" DIVISION", "").str.title().tolist()[-1]
fig.add_artist(plt.Rectangle((fx(LEFT - 1.5), fy(273.5)), fx(RIGHT - LEFT + 3), 8.5 / 297, facecolor="#eef3fa", edgecolor="none"))
fig.text(fx(LEFT), fy(266.5),
         "Checked against the 2023 Census: the survey uses the census's 31 divisions and 136 districts. Its household counts are "
         f"{(chk.hies_households.sum() / chk.census_households.sum() - 1) * 100:.0f}% above the census\n"
         f"nationally, in line with population growth since 2023, and within 15% of the census in {within} of {len(chk)} "
         f"divisions ({out_names}: {(1 - outside['hies / census, households'].max()) * 100:.0f}–"
         f"{(1 - outside['hies / census, households'].min()) * 100:.0f}% below).",
         fontsize=6.3, color=NAVY, fontweight="bold", va="top", linespacing=1.45)

# ---- footer
rule(275)
fig.text(fx(LEFT), fy(276.5),
         "Source: Household Integrated Economic Survey (HIES) 2024-25, Pakistan Bureau of Statistics; 30,123 households, weighted to "
         "represent all households; excludes AJK and\nGilgit-Baltistan. Each division includes its cities and villages. Meat is "
         "recorded for the last two weeks and converted to a month; it includes meat from own animals and gifts (incl. Eid).\n"
         "Spend per household = meat and fish spending per household per month, in 2023 purchasing-power-parity (PPP) dollars; "
         f"$1 = Rs {RS_PER_USD23:.2f} in 2024-25 prices.\n*Fewer than 300 households surveyed in the division: treat the "
         "figures as indicative. Division figures are less precise than provincial ones.",
         fontsize=6.0, color=INK2, va="top", linespacing=1.45)
name = fig.text(fx(LEFT), fy(290), AUTHOR, fontsize=8.5, fontweight="bold", color=INK, va="top")
fig.canvas.draw()
fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(290), f", {INSTITUTION}", fontsize=8.5, color=INK, va="top")
fig.text(fx(RIGHT), fy(290), DATE, fontsize=8.5, color=INK, va="top", ha="right")

fig.savefig(FIG / "meat_by_division_infographic.pdf")
fig.savefig(FIG / "meat_by_division_infographic.png", dpi=200)
print("wrote", FIG / "meat_by_division_infographic.pdf")
