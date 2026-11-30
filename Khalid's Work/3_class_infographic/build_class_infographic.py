"""One-page infographic: Pakistan's social classes in 2024-25 (HIES 2024-25), in the style of the KIDE fact sheets
("Pakistan's Booming Middle and Affluent Class", 2018; "Household Consumption in Urban Pakistan", 2019).

Panels
    1. Number of households in each class (million)
    2. Main source of household cash income, % of households in each class
    3. Annual consumption of each class ($ billion, 2023 PPP)
    4. Durable ownership, % of households in each class (shaded table)

Classes: spending per person per day in 2023 PPP dollars, fixed lines $3 / $6 / $10 / $20 (same as
../1_social_classes/HOW_CLASSES_ARE_DEFINED.pdf and ../reports/build_reports.py).
Unit of analysis: the household. Everything is weighted by the household weight; population appears only as the
extrapolated total.

Run from this folder:  python build_class_infographic.py
Needs: ../0_household_master/outputs/household_master.csv and ../../HIES 2024_2025/Stata data/sec_1b_emp_income.dta
Writes: outputs/class_infographic_2024_25.pdf / .png and outputs/class_infographic_2024_25_data.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
DATA = WORK.parent / "HIES 2024_2025" / "Stata data"
OUT = HERE / "outputs"
OUT.mkdir(exist_ok=True)

# ----------------------------------------------------------------------------------------------- class lines
# Same constants as ../reports/build_reports.py (keep the two in step).
# World Bank WDI: PPP conversion factor, private consumption (PA.NUS.PRVT.PP), Pakistan 2023; CPI (FP.CPI.TOTL, 2010 = 100).
# HIES fieldwork ran Oct 2024 - Jun 2025, so the survey price level is the average of the 2024 and 2025 CPI.
PPP_2023 = 59.2849
CPI_2023 = 343.42108
CPI_HIES = (386.80386 + 400.51819) / 2
RS_PER_USD23 = PPP_2023 * CPI_HIES / CPI_2023          # Rs per 2023 PPP $ in 2024-25 prices (about 67.96)
DAYS = 365 / 12
LINES_USD = np.array([3, 6, 10, 20])                   # $ per person per day, 2023 PPP
CUTS = LINES_USD * DAYS * RS_PER_USD23                 # Rs per person per month
NAMES = ["Lower", "Lower-middle", "Middle", "Upper-middle", "Upper"]
RANGES = ["< $3", "$3–6", "$6–10", "$10–20", "> $20"]

# ----------------------------------------------------------------------------------------------- data
d = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False)
d["cls"] = np.searchsorted(CUTS, d.exp_per_person, side="right") + 1
W = d.weight
N_HH, N_POP = W.sum(), d.pop_weight.sum()
K = range(1, 6)
in_k = [d.cls == k for k in K]
hh_k = np.array([W[s].sum() for s in in_k])                       # households in each class
share_k = hh_k / N_HH * 100

# ---- panel 1: households and household size
size_k = np.array([np.average(d.hhsize[s], weights=W[s]) for s in in_k])

# ---- panel 3: annual consumption, $ billion (2023 PPP)
cons_k = np.array([(d.exp_total[s] * W[s]).sum() for s in in_k]) * 12 / RS_PER_USD23 / 1e9
cons_share = cons_k / cons_k.sum() * 100
cons_hh = np.array([np.average(d.exp_total[s], weights=W[s]) for s in in_k]) * 12 / RS_PER_USD23   # $ per household per year

# ---- panel 2: main source of household cash income
# Section 1B earnings are split by the worker's employment status (s1bq02 for the main job, s1bq91 for a second job),
# using the same yearly totals as income_cash_month in the household master file.
emp = pd.read_stata(DATA / "sec_1b_emp_income.dta", convert_categoricals=False)
pos = lambda s: s.fillna(0).clip(lower=0)
months = emp.s1bq07.fillna(12).clip(1, 12)
main_year = np.where(pos(emp.s1bq08) > 0, pos(emp.s1bq08), pos(emp.s1bq06) * months)
STATUS_SRC = {4: "wage", 5: "wage", 1: "business", 2: "business", 3: "business", 6: "business",
              7: "farm", 8: "farm", 9: "farm", 10: "farm"}
src_main = emp.s1bq02.map(STATUS_SRC).fillna("other")
src_second = emp.s1bq91.map(STATUS_SRC).fillna(src_main)
src_otherwork = src_main.where(src_main != "other", "wage")       # other casual work of someone with no main job -> wages
parts = pd.concat([
    pd.DataFrame({"hhcode": emp.hhcode, "src": src_main, "rs": main_year}),
    pd.DataFrame({"hhcode": emp.hhcode, "src": src_second, "rs": pos(emp.s1bq10)}),
    pd.DataFrame({"hhcode": emp.hhcode, "src": src_otherwork, "rs": pos(emp.s1bq11)}),
    pd.DataFrame({"hhcode": emp.hhcode, "src": "wage", "rs": pos(emp.s1bq12)}),       # wages received in kind and sold
    pd.DataFrame({"hhcode": emp.hhcode, "src": "other", "rs": pos(emp.s1bq13)}),      # pensions
])
by_src = parts.pivot_table(index="hhcode", columns="src", values="rs", aggfunc="sum", fill_value=0) / 12
by_src = by_src.reindex(d.hhcode).fillna(0)
assert np.allclose(by_src.sum(axis=1).to_numpy(), d.income_cash_month.to_numpy(), atol=1), "Section 1B split does not add up"

remit = (d.tr_remit_domestic + d.tr_remit_abroad).to_numpy()
other_tr = (d.transfers - d.tr_remit_domestic - d.tr_remit_abroad).to_numpy()   # BISP, other govt aid, other transfers
SOURCES = ["Wages & salaries", "Own business", "Farming & livestock", "Remittances", "Pension, BISP & other"]
amounts = np.column_stack([by_src["wage"], by_src["business"], by_src["farm"], remit,
                           by_src["other"] + other_tr + d.property_income.to_numpy()])
main_src = np.where(amounts.max(axis=1) > 0, amounts.argmax(axis=1), len(SOURCES))   # last = no cash income
SRC_ALL = SOURCES + ["No cash income"]
src_pct = np.array([[W[s & (main_src == j)].sum() / W[s].sum() * 100 for j in range(len(SRC_ALL))] for s in in_k])
src_all = np.array([W[main_src == j].sum() / N_HH * 100 for j in range(len(SRC_ALL))])

# ---- panel 4: durable ownership (% of households owning at least one)
DUR = [("Motorcycle", ["own_motorcycle", "own_scooter"]), ("Fridge", ["own_refrigerator", "own_freezer"]),
       ("Washing machine", ["own_washing_machine"]), ("TV", ["own_television", "own_lcd_led"]),
       ("Solar panel", ["own_solar_panel"]), ("Air conditioner", ["own_air_conditioner"]), ("Car", ["own_car"])]
own = {}
def add_item(lab, has):
    own[lab] = [W[has & s].sum() / W[s].sum() * 100 for s in in_k] + [W[has].sum() / N_HH * 100]
for lab, cols in DUR:
    add_item(lab, d[cols].fillna(0).sum(axis=1) > 0)
# digital items: smartphone from Section 2C (any member owns one); internet and computers asked of the household in Section 5M1
h5 = pd.read_stata(DATA / "sec_05m1_housingchar.dta", convert_categoricals=False).set_index("hhcode").reindex(d.hhcode)
# Households reporting internet at home (s5m1q111a) are almost exactly those where a member owns a smartphone
# (99.9% weighted agreement; home internet is mostly mobile data), so the two are shown as one row.
smart, net = d.n_own_smartphone.fillna(0).to_numpy() > 0, (h5.s5m1q111a == 1).to_numpy()
SMART_NET_AGREE = W[smart == net].sum() / N_HH * 100
add_item("Smartphone &\ninternet", smart)
add_item("Laptop or computer", ((h5.s5m1q115a == 1) | (h5.s5m1q116a == 1)).to_numpy())

# ----------------------------------------------------------------------------------------------- print + save numbers
print(f"Rs per 2023 PPP $: {RS_PER_USD23:.2f}; lines Rs/person/month: {np.round(CUTS).astype(int)}")
print(f"Households {N_HH/1e6:.2f} m, people {N_POP/1e6:.1f} m, sample {len(d)}")
tab = pd.DataFrame({"class": NAMES, "range_usd_day": RANGES, "households_m": hh_k / 1e6, "pct_households": share_k,
                    "people_per_household": size_k, "consumption_usd_bn": cons_k, "pct_consumption": cons_share,
                    "consumption_usd_per_household": cons_hh})
for j, s in enumerate(SRC_ALL):
    tab[f"main_source_pct: {s}"] = src_pct[:, j]
for lab in own:
    tab[f"own_pct: {lab}"] = own[lab][:5]
all_row = {"class": "All households", "households_m": N_HH / 1e6, "pct_households": 100,
           "people_per_household": N_POP / N_HH, "consumption_usd_bn": cons_k.sum(), "pct_consumption": 100,
           "consumption_usd_per_household": np.average(d.exp_total, weights=W) * 12 / RS_PER_USD23,
           **{f"main_source_pct: {s}": src_all[j] for j, s in enumerate(SRC_ALL)},
           **{f"own_pct: {lab}": own[lab][5] for lab in own}}
tab = pd.concat([tab, pd.DataFrame([all_row])], ignore_index=True)
tab.to_csv(OUT / "class_infographic_2024_25_data.csv", index=False, float_format="%.2f")
with pd.option_context("display.width", 250, "display.max_columns", 50, "display.float_format", "{:.1f}".format):
    print(tab.set_index("class").T)

# =============================================================================================== drawing
from matplotlib.colors import LinearSegmentedColormap

INK, INK2, MUTED, GRID, AXIS, NAVY = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#0d366b"
# Classes run from poorer to richer: orange -> grey (middle) -> blue, so each class has its own colour and the order
# still shows. Validated: adjacent pairs pass colour-vision and normal-vision checks (the grey midpoint is neutral by design).
CLASS_COLORS = ["#c24a1b", "#f0925e", "#8a8983", "#6da7ec", "#1c5cab"]
# Income sources are unordered: two neutrals plus three validated hues that are not used for any class.
SRC_COLORS = ["#52514e", "#6250d6", "#008300", "#eda100", "#c3c2b7"]
SRC_TEXT = ["white", "white", "white", INK, INK]
SRC_NAMES = ["Wages & salaries", "Own business", "Farming & livestock", "Remittances", "Pension, BISP & other"]
# Durable ownership is a magnitude (0-100%), so one hue light -> dark; teal keeps it apart from the class colours.
HEAT = LinearSegmentedColormap.from_list("heat", ["#f1f8f7", "#bfe3dc", "#6cbfb0", "#2a8c7d", "#0f5c52"])


def text_on(rgba):
    """Ink or white, whichever reads better on a fill (relative luminance)."""
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgba[:3]]
    return INK if 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.25 else "white"
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 8, "text.color": INK, "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.major.size": 0, "ytick.major.size": 0, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "legend.fontsize": 7.5, "pdf.fonttype": 42,
    "text.parse_math": False,                                  # "$" is a currency sign here, not maths markup
})
pct = lambda v: "<1%" if 0 < v < 0.5 else f"{v:.0f}%"
LEFT, RIGHT = 16, 194                                          # page margins, mm

fig = plt.figure(figsize=(8.27, 11.69))                       # A4 portrait
fx = lambda mm: mm / 210
fy = lambda mm: 1 - mm / 297                                  # measured from the top of the page


def panel(left, top, width, height):
    """Axes placed in mm from the top-left of the page."""
    return fig.add_axes([fx(left), fy(top + height), fx(width), height / 297])


def panel_title(left_mm, top_mm, text, sub):
    fig.text(fx(left_mm), fy(top_mm), text, fontsize=10.5, fontweight="bold", color=NAVY, va="top")
    fig.text(fx(left_mm), fy(top_mm + 5), sub, fontsize=7.2, color=INK2, va="top")


def rule(y_mm, lw=0.6, color=AXIS):
    fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(y_mm)] * 2, color=color, lw=lw))


def class_ticks(ax):
    labels = [n.replace("-", "-\n") + "\n" + r if "-" in n else n + "\n\n" + r for n, r in zip(NAMES, RANGES)]
    ax.set_xticks(np.arange(5), labels, fontsize=7.2)


# ---- header
fig.text(0.5, fy(11), "Pakistan's Social Classes in 2024-25: Households, Income and Assets",
         ha="center", va="top", fontsize=14, fontweight="bold", color=NAVY)
mid2 = share_k[1] + share_k[2]
top2, top2_cons = share_k[3] + share_k[4], cons_share[3] + cons_share[4]
fig.text(fx(LEFT), fy(21),
         f"Pakistan's {N_HH/1e6:.1f} million households ({N_POP/1e6:.0f} million people) spend ${cons_k.sum():.0f} billion a year. "
         f"{mid2:.0f}% of households\nare lower-middle or middle class, spending $3–10 per person a day. The upper-middle and upper\n"
         f"classes are {top2:.0f}% of households but account for {top2_cons:.0f}% of all consumption, while "
         f"{hh_k[0]/1e6:.1f} million households ({share_k[0]:.0f}%)\nspend less than $3 per person a day.",
         fontsize=10, fontweight="bold", fontstyle="italic", va="top", linespacing=1.4)
fig.text(fx(LEFT), fy(45),
         f"Note: $ = 2023 purchasing-power-parity (PPP) dollars; $1 = Rs {RS_PER_USD23:.2f} in 2024-25 prices. "
         "Classes by household spending per person per day: Lower < $3,\n"
         "Lower-middle $3–6, Middle $6–10, Upper-middle $10–20, Upper > $20. "
         "All shares are % of households, weighted by the household weight.",
         fontsize=7.4, color=INK2, va="top", linespacing=1.45)
rule(55, lw=1.2, color=NAVY)

# ---- panel 1: number of households
x = np.arange(5)
panel_title(LEFT, 60, "Number of households", f"{N_HH/1e6:.1f} million households; label = million and % of households")
ax = panel(LEFT + 12, 74, 74, 50)
ax.bar(x, hh_k / 1e6, 0.66, color=CLASS_COLORS, edgecolor="white", linewidth=1)
for i in range(5):
    ax.text(i, hh_k[i] / 1e6 + 0.4, f"{hh_k[i]/1e6:.1f}m", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.text(i, hh_k[i] / 1e6 + 2.2, pct(share_k[i]), ha="center", va="bottom", fontsize=7.5, color=INK2)
class_ticks(ax)
ax.set_ylim(0, 22); ax.set_yticks([0, 5, 10, 15, 20]); ax.set_ylabel("Households (million)")
ax.yaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)

# ---- panel 2: consumption
panel_title(108, 60, "Consumption", f"${cons_k.sum():.0f} billion a year; label = $ billion and % of all consumption")
ax = panel(108 + 12, 74, 74, 50)
ax.bar(x, cons_k, 0.66, color=CLASS_COLORS, edgecolor="white", linewidth=1)
for i in range(5):
    ax.text(i, cons_k[i] + 4, f"${cons_k[i]:.0f}b", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.text(i, cons_k[i] + 21, pct(cons_share[i]), ha="center", va="bottom", fontsize=7.5, color=INK2)
class_ticks(ax)
ax.set_ylim(0, 230); ax.set_yticks([0, 50, 100, 150, 200]); ax.set_ylabel("$ billion a year (2023 PPP)")
ax.yaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)

# ---- middle text
fig.text(fx(LEFT), fy(144),
         f"Wages are the main income of {src_pct[0,0]:.0f}% of lower-class households but only {src_pct[4,0]:.0f}% of upper-class ones, where\n"
         f"own business ({src_pct[4,1]:.0f}%) and remittances ({src_pct[4,3]:.0f}%) matter more. Most upper-class households own a fridge "
         f"({own['Fridge'][4]:.0f}%)\nand half own a car ({own['Car'][4]:.0f}%); solar panels are owned by about a quarter of households in every class.",
         fontsize=9, fontweight="bold", fontstyle="italic", va="top", linespacing=1.4)
rule(162)

# ---- panel 3: main source of income (100% stacked bars)
panel_title(LEFT, 168, "Classes and their main source of income", "% of households, by the largest source of household cash income")
ax = panel(LEFT + 22, 184, 66, 60)
src5 = np.column_stack([src_pct[:, :4], src_pct[:, 4] + src_pct[:, 5]])      # "no cash income" (0.2%) joins the last group
rows = np.vstack([src5, np.r_[src_all[:4], src_all[4] + src_all[5]]])
y = np.r_[np.arange(5)[::-1] + 1.45, 0]                       # classes top to bottom, then a gap, then all households
for i, (r, yy) in enumerate(zip(rows, y)):
    left = 0
    for j, v in enumerate(r):
        ax.barh(yy, v, 0.72, left=left, color=SRC_COLORS[j], edgecolor="white", linewidth=1)
        if v >= 6:
            ax.text(left + v / 2, yy, f"{v:.0f}", ha="center", va="center", fontsize=7.2, color=SRC_TEXT[j],
                    fontweight="bold" if i == 5 else "normal")
        left += v
ax.set_yticks(y, NAMES + ["All households"], fontsize=7.5)
ax.get_yticklabels()[5].set_fontweight("bold")
ax.set_xlim(0, 100); ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
ax.spines["left"].set_visible(False)
ax.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in SRC_COLORS], SRC_NAMES,
          loc="upper left", bbox_to_anchor=(-0.33, -0.08), ncol=3, fontsize=6.8,
          handlelength=1, columnspacing=1, handletextpad=0.4)

# ---- panel 4: durable ownership, as a shaded table (read each row left to right)
panel_title(108, 168, "Durable ownership", "% of households in each class that own the item")
order = sorted(own, key=lambda k: -own[k][5])
ax = panel(108 + 23, 184, 63, 66)
col_x = np.r_[np.arange(5), 5.25]                             # five classes, a small gap, then all households
for r, lab in enumerate(order):
    for c in range(6):
        v = own[lab][c]
        ax.add_patch(plt.Rectangle((col_x[c] - 0.5, r - 0.5), 1, 1, color=HEAT(v / 100), ec="white", lw=1.5))
        ax.text(col_x[c], r, pct(v), ha="center", va="center", fontsize=7.4,
                color=text_on(HEAT(v / 100)), fontweight="bold" if c == 5 else "normal")
ax.set_xlim(-0.5, 5.75); ax.set_ylim(len(order) - 0.5, -0.5)
ax.set_yticks(range(len(order)), order, fontsize=7.5)
ax.xaxis.tick_top()
ax.set_xticks(col_x, ["Lower", "Lower-\nmiddle", "Middle", "Upper-\nmiddle", "Upper", "All"], fontsize=7.2)
ax.get_xticklabels()[5].set_fontweight("bold")
for s in ax.spines.values():
    s.set_visible(False)
fig.text(fx(108), fy(253), "Read across each row: darker shading = more households own the item.\n"
         f"Example: {own['Fridge'][0]:.0f}% of lower-class and {own['Fridge'][4]:.0f}% of upper-class households own a fridge.",
         fontsize=6.8, color=INK2, va="top", ha="left", linespacing=1.45)

# ---- footer
rule(264)
fig.text(fx(LEFT), fy(266),
         "Data source: Household Integrated Economic Survey (HIES) 2024-25, Pakistan Bureau of Statistics; 30,123 households, weighted by the household weight; "
         "excludes AJK and Gilgit-Baltistan.\n"
         "Spending includes imputed consumption (e.g. rent of an owned home, own produce). Main income source: the largest of wages, own business, farming, "
         "remittances and\nother cash income (pensions, BISP and other transfers, rent and profit). Motorcycle includes scooter; fridge includes freezer; "
         "TV includes LCD/LED; laptop or computer includes desktop.\n"
         "Smartphone & internet: a member owns a smartphone; the households reporting internet at home are the same "
         f"({SMART_NET_AGREE:.1f}% agreement), as home internet is mostly mobile data.\n"
         "Layout follows the KIDE fact sheets (J. A. Ghani, 2018, 2019).",
         fontsize=6.0, color=INK2, va="top", linespacing=1.45)

# ---- author (as on the KIDE sheets: name and institution on the left, date on the right)
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "27 Nov 2026"
# one line, in the formal order: name (bold), then affiliation after a comma
name = fig.text(fx(LEFT), fy(286), AUTHOR, fontsize=8.5, fontweight="bold", color=INK, va="top")
fig.canvas.draw()
name_end = name.get_window_extent().x1 / fig.bbox.width
fig.text(name_end, fy(286), f", {INSTITUTION}", fontsize=8.5, color=INK, va="top")
fig.text(fx(RIGHT), fy(286), DATE, fontsize=8.5, color=INK, va="top", ha="right")

fig.savefig(OUT / "class_infographic_2024_25.pdf")
fig.savefig(OUT / "class_infographic_2024_25.png", dpi=200)
print("wrote", OUT / "class_infographic_2024_25.pdf")
