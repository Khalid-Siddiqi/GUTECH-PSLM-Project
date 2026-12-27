"""One-page A4 table: the 31 divisions with their code, households, population and % of households in each class.

Inputs (run their scripts first):
    tables/by_division.csv, tables/by_province.csv          consumption_items_geography.py (class shares, households)
    ../0_household_master/outputs/household_master.csv      household weight and size (population = weight x size)
    ../0_household_master/tables/*_hies_vs_census_2023.csv  Census 2023 population by district -> division
    ../../HIES 2024_2025/Coding-Scheme-HIES-2024-25-RUralUrban.xlsx   division codes and names

Unit: the household. Class shares are % of households (household weight). Population (weight x household size) is
shown only as the extrapolated population of each division, next to the Census 2023 count as a check.
Classes: household spending per person per day in 2023 PPP dollars, lines at $3 / $6 / $10 / $20.

Run from this folder:  python build_division_class_table.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
TAB, FIG = HERE / "tables", HERE / "charts"
CLASSES = ["Lower", "Lower-middle", "Middle", "Upper-middle", "Upper"]
RANGES = ["< $3", "$3–6", "$6–10", "$10–20", "> $20"]
PROV_ORDER = [("Khyber Pakhtunkhwa", 1), ("Punjab", 2), ("Sindh", 3), ("Balochistan", 4), ("Islamabad", 6)]

# ----------------------------------------------------------------------------------------------- data
div = pd.read_csv(TAB / "by_division.csv")
prov = pd.read_csv(TAB / "by_province.csv").set_index("group")

# division codes and names from the PBS coding scheme
sch = pd.read_excel(WORK.parent / "HIES 2024_2025" / "Coding-Scheme-HIES-2024-25-RUralUrban.xlsx",
                    sheet_name="Urban coding sheet", header=2).dropna(subset=["PR code"])
sch.columns = ["province", "division", "code", "urban"]
sch["code"] = (sch.code // 10).astype(int)
sch["name"] = sch.division.str.replace(" DIVISION", "").str.title().replace({"Federal Capital Area": "Islamabad"})
code_of = dict(zip(sch.name, sch.code))
missing = set(div.group) - set(code_of)
assert not missing, missing
div["code"] = div.group.map(code_of)

# population: HIES extrapolated (weight x household size) and Census 2023
m = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv",
                usecols=["prcode", "weight", "hhsize", "exp_total", "exp_per_person"])
m["code"] = m.prcode // 1_000_000

# consumption in 2023 PPP dollars (same rate as the class lines; taken from the Experiment 4 tables)
RS_PER_USD23 = (prov["meat & fish Rs/household/month"] / prov["meat & fish $/household/month (2023 PPP)"]).iloc[0]
DAYS = 365 / 12


def consumption(mask):
    """Total consumption ($ bn a year) and per capita consumption ($ a day) = total / population, so that
    total = per capita x households x average household size. Also the household-weighted mean of per-person spending."""
    w, x, n = m.weight[mask], m.exp_total[mask], m.hhsize[mask]
    total_rs_month = (w * x).sum()
    return dict(total_bn=total_rs_month * 12 / RS_PER_USD23 / 1e9,
                pcc_day=total_rs_month / (w * n).sum() / DAYS / RS_PER_USD23,
                pcc_day_household_mean=(w * m.exp_per_person[mask]).sum() / w.sum() / DAYS / RS_PER_USD23,
                avg_hhsize=(w * n).sum() / w.sum(), _households=w.sum())
pop = (m.weight * m.hhsize).groupby(m.code).sum()
div["population_m"] = div.code.map(pop) / 1e6
cd = pd.read_csv(WORK / "0_household_master/tables/districts_hies_vs_census_2023.csv")
cv = pd.read_csv(WORK / "0_household_master/tables/divisions_hies_vs_census_2023.csv")
cen_pop = cd.groupby("census_division").population.sum().rename(index=dict(zip(cv.census_division, cv.division_code)))
div["census_pop_m"] = div.code.map(cen_pop) / 1e6
assert div.census_pop_m.notna().all()

# rows: province header, its divisions in code order, then Pakistan
rows = []
for pname, pdig in PROV_ORDER:
    p = prov.loc[pname]
    mask = (m.code // 10) == pdig
    rows.append(dict(kind="province", code="61" if pname == "Islamabad" else str(pdig), name=pname if pname != "Islamabad" else "Islamabad Capital Territory",
                     households_m=p.households_m, population_m=(m.weight * m.hhsize)[mask].sum() / 1e6,
                     census_pop_m=div[div.code // 10 == pdig].census_pop_m.sum(), sample=p.sample_households,
                     small=False, **consumption(mask), **{c: p[f"% {c}"] for c in CLASSES}))
    if pname == "Islamabad":
        continue                                               # its one division is the territory itself
    for _, r in div[div.code // 10 == pdig].sort_values("code").iterrows():
        rows.append(dict(kind="division", code=str(r.code), name=r.group, households_m=r.households_m,
                         population_m=r.population_m, census_pop_m=r.census_pop_m, sample=r.sample_households,
                         small=bool(r["small sample (<300 households or <25 PSUs)"]), **consumption(m.code == r.code),
                         **{c: r[f"% {c}"] for c in CLASSES}))
pk = prov.loc["Pakistan"]
rows.append(dict(kind="total", code="", name="Pakistan", households_m=pk.households_m,
                 population_m=(m.weight * m.hhsize).sum() / 1e6, census_pop_m=div.census_pop_m.sum(),
                 sample=pk.sample_households, small=False, **consumption(np.ones(len(m), bool)),
                 **{c: pk[f"% {c}"] for c in CLASSES}))
T = pd.DataFrame(rows)
# the user's identity: total = pcc x households x average household size (per year, $)
chk_total = T.pcc_day * DAYS * 12 * T._households * T.avg_hhsize / 1e9
assert np.allclose(chk_total, T.total_bn, rtol=1e-9), (chk_total - T.total_bn).abs().max()
assert np.allclose(T._households / 1e6, T.households_m, atol=6e-4)
T = T.drop(columns="_households")
assert abs(T[T.kind == "division"].total_bn.sum() + T[T.name == "Islamabad Capital Territory"].total_bn.item()
           - T[T.kind == "total"].total_bn.item()) < 0.01
assert abs(T[T.kind == "division"].households_m.sum() + prov.loc["Islamabad"].households_m - pk.households_m) < 0.01
out = T.rename(columns={c: f"% households {c}" for c in CLASSES})
out.to_csv(TAB / "division_codes_population_classes.csv", index=False, float_format="%.3f")
print(out.drop(columns=["small"]).to_string(index=False, float_format="{:,.2f}".format))

# =============================================================================================== page (A4 landscape)
INK, INK2, GRID, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b", "#f6f6f3"
CLASS_COLORS = ["#c24a1b", "#f0925e", "#8a8983", "#6da7ec", "#1c5cab"]      # validated (Experiment 3)
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "30 Nov 2026"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 7.5, "text.color": INK, "text.parse_math": False,
                     "pdf.fonttype": 42})
def text_on(rgb):
    """Ink or white, whichever reads better on a fill (relative luminance)."""
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return INK if 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2] > 0.25 else "white"


W_MM, H_MM = 297, 210
fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
fx = lambda mm: mm / W_MM
fy = lambda mm: 1 - mm / H_MM
LEFT, RIGHT = 12, 285


def text(x, y, s, **kw):
    kw.setdefault("va", "center")
    fig.text(fx(x), fy(y), s, **kw)


text(LEFT, 10, "Households, Population and Consumption Classes by Division, Pakistan 2024-25", fontsize=14, fontweight="bold",
     color=NAVY)
text(LEFT, 17, "Division code: first two digits of the HIES household code (first digit = province).  Class: household "
     "consumption expenditure per capita per day, 2023 PPP $ ($1 = Rs 67.96).", fontsize=7.8, color=INK2)
text(LEFT, 21, "Class shares are percentages of households in the division and sum to 100.  Per capita consumption = total consumption ÷ population; total = per capita × households × household size.", fontsize=7.8, color=INK2)

# columns (x in mm; right-aligned numbers). Class shares are shown as numbers only (no bars: they repeated the numbers).
X = dict(code=LEFT + 1, name=LEFT + 9, hh=92, size=113, pop=135, cen=157, pcc=182, tot=207,
         cls=[227, 241, 255, 269, 283])
TOP, ROW = 38, 3.35
hy = TOP - 5.4
FS = 8                                                         # body font size
text(X["code"], hy, "Code", fontsize=7.4, fontweight="bold", color=INK2)
text(X["name"], hy, "Division", fontsize=7.4, fontweight="bold", color=INK2)
for key, line1, line2 in [("hh", "Households", "(million)"), ("size", "Persons per", "household"),
                          ("pop", "Population", "2024-25 (m)"), ("cen", "Census 2023", "population (m)"),
                          ("pcc", "Per capita", "cons., $/day"), ("tot", "Total cons.", "$ bn/year")]:
    text(X[key], hy - 1.6, line1, fontsize=7.4, fontweight="bold", color=INK2, ha="right")
    text(X[key], hy + 1.6, line2, fontsize=6.9, color=INK2, ha="right")
CLS_L = X["cls"][0] - 11                                        # spanning header over the five class columns
text((CLS_L + X["cls"][-1]) / 2, hy - 7.2, "% of households by class", fontsize=7.4, fontweight="bold", color=INK2, ha="center")
fig.add_artist(plt.Line2D([fx(CLS_L), fx(X["cls"][-1])], [fy(hy - 5.4)] * 2, color=AXIS, lw=0.7))
for x, c, r in zip(X["cls"], CLASSES, RANGES):                 # three-line headers so the class names don't collide
    top, bottom = (c.split("-")[0] + "-", c.split("-")[1]) if "-" in c else ("", c)
    text(x, hy - 3.2, top, fontsize=7.4, fontweight="bold", color=INK2, ha="right")
    text(x, hy, bottom, fontsize=7.4, fontweight="bold", color=INK2, ha="right")
    text(x, hy + 3.2, r, fontsize=6.9, color=INK2, ha="right")
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(TOP - 1.2)] * 2, color=NAVY, lw=0.9))

y = TOP + ROW / 2
for i, r in T.iterrows():
    bold = r.kind in ("province", "total")
    if r.kind in ("province", "total"):
        fig.add_artist(plt.Rectangle((fx(LEFT - 1), fy(y + ROW / 2)), fx(RIGHT - LEFT + 2), ROW / H_MM,
                                     facecolor="#e8eef7" if r.kind == "province" else "#dfe6f1", edgecolor="none", zorder=-1))
    elif i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT - 1), fy(y + ROW / 2)), fx(RIGHT - LEFT + 2), ROW / H_MM,
                                     facecolor=PANEL, edgecolor="none", zorder=-1))
    w = "bold" if bold else "normal"
    name = r["name"] + ("*" if r.small else "")
    text(X["code"], y, r.code, fontsize=FS, fontweight=w, color=NAVY if bold else INK)
    text(X["name"] + (0 if bold else 2), y, name, fontsize=FS, fontweight=w, fontstyle="italic" if r.small else "normal",
         color=NAVY if bold else INK)
    text(X["hh"], y, f"{r.households_m:.2f}", fontsize=FS, ha="right", fontweight=w)
    text(X["size"], y, f"{r.avg_hhsize:.1f}", fontsize=FS, ha="right", fontweight=w)
    text(X["pop"], y, f"{r.population_m:.1f}", fontsize=FS, ha="right", fontweight=w)
    text(X["cen"], y, f"{r.census_pop_m:.1f}", fontsize=FS, ha="right", fontweight=w, color=INK2)
    text(X["pcc"], y, f"{r.pcc_day:.2f}", fontsize=FS, ha="right", fontweight=w)
    text(X["tot"], y, f"{r.total_bn:.1f}", fontsize=FS, ha="right", fontweight=w)
    for x, c in zip(X["cls"], CLASSES):
        text(x, y, f"{r[c]:.0f}" if r[c] >= 0.5 else ("<1" if r[c] > 0 else "0"), fontsize=FS, ha="right", fontweight=w)
    y += ROW
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(y - 0.2)] * 2, color=NAVY, lw=0.9))

# coverage and notes, in the style of a statistical table footnote
fig.text(fx(LEFT), fy(y + 3.2), "Coverage", fontsize=8.5, fontweight="bold", color=INK, va="top")
coverage = ["1.  31 divisions of the four provinces and Islamabad Capital Territory, as in the 2023 Population and Housing Census.",
            "2.  Azad Jammu & Kashmir and Gilgit-Baltistan (6 divisions; codes 71–73, 81–83) are not included in the public HIES "
            "2024-25 data.",
            "3.  Gujrat and Mianwali divisions are not identified separately. Gujrat and Mandi Bahauddin districts are included in "
            "Gujranwala (24); Mianwali and Bhakkar in Sargodha (22)."]
fig.text(fx(LEFT), fy(y + 7.6), "\n".join(coverage), fontsize=7.8, color=INK, va="top", linespacing=1.5)
fig.text(fx(LEFT), fy(y + 20.8), "Notes", fontsize=8.5, fontweight="bold", color=INK, va="top")
fig.text(fx(LEFT), fy(y + 25.2),
         "*  Sample of fewer than 300 households; estimates are indicative.  Households and population (2024-25): HIES weighted "
         "estimates; within 15% of Census 2023 in 28 of 31 divisions.\n"
         "Source: Pakistan Bureau of Statistics, Household Integrated Economic Survey (HIES) 2024-25, 30,123 households; "
         "Population and Housing Census 2023, Table 1.",
         fontsize=7.4, color=INK2, va="top", linespacing=1.5)
name = fig.text(fx(LEFT), fy(205), AUTHOR, fontsize=8, fontweight="bold", va="top")
fig.canvas.draw()
fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(205), f", {INSTITUTION}", fontsize=8, va="top")
fig.text(fx(RIGHT), fy(205), DATE, fontsize=8, va="top", ha="right")
page1 = fig


# =============================================================================================== page 2: divisions ranked by pcc
def sign(f):
    n = f.text(fx(LEFT), fy(205), AUTHOR, fontsize=8, fontweight="bold", va="top")
    f.canvas.draw()
    f.text(n.get_window_extent().x1 / f.bbox.width, fy(205), f", {INSTITUTION}", fontsize=8, va="top")
    f.text(fx(RIGHT), fy(205), DATE, fontsize=8, va="top", ha="right")


PROV_OF = {"1": "Khyber Pakhtunkhwa", "2": "Punjab", "3": "Sindh", "4": "Balochistan", "6": "Islamabad"}
R = T[(T.kind == "division") | (T.code == "61")].copy()
R["name"] = R["name"].replace({"Islamabad Capital Territory": "Islamabad"})
R["province"] = R.code.str[0].map(PROV_OF)
R = R.sort_values("pcc_day", ascending=False).reset_index(drop=True)
PK_PCC = T[T.kind == "total"].pcc_day.item()
BAR = "#1d7766"                                                 # one series: a single colour (not a class colour)

fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
fig.text(fx(LEFT), fy(10), "Per Capita Consumption by Division, Pakistan 2024-25 (ranked)", fontsize=14, fontweight="bold",
         color=NAVY, va="center")
fig.text(fx(LEFT), fy(17), f"Household consumption expenditure per person per day, 2023 PPP $ ($1 = Rs {RS_PER_USD23:.2f}); "
         "per capita = total consumption of the division ÷ its population. Dashed line: Pakistan.",
         fontsize=7.8, color=INK2, va="center")
TOP2, ROW2 = 31, 4.75
C2 = dict(rank=LEFT + 5, code=LEFT + 9, name=LEFT + 17, prov=LEFT + 62, bar=(112, 272))
for x, lab, ha in [(C2["rank"], "Rank", "right"), (C2["code"], "Code", "left"), (C2["name"], "Division", "left"),
                   (C2["prov"], "Province", "left")]:
    fig.text(fx(x), fy(TOP2 - 3.2), lab, fontsize=7.4, fontweight="bold", color=INK2, va="center", ha=ha)
fig.text(fx(C2["bar"][0]), fy(TOP2 - 3.2), "Per capita consumption, $ per person per day", fontsize=7.4, fontweight="bold",
         color=INK2, va="center")
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(TOP2 - 1)] * 2, color=NAVY, lw=0.9))
n2 = len(R)
ax = fig.add_axes([fx(C2["bar"][0]), fy(TOP2 + n2 * ROW2), fx(C2["bar"][1] - C2["bar"][0]), n2 * ROW2 / H_MM])
XMAX = 12.5
ax.set_xlim(0, XMAX); ax.set_ylim(n2 - 0.5, -0.5)
for i, r in R.iterrows():
    yy = TOP2 + (i + 0.5) * ROW2
    if i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT - 1), fy(yy + ROW2 / 2)), fx(RIGHT - LEFT + 2), ROW2 / H_MM,
                                     facecolor=PANEL, edgecolor="none", zorder=-1))
    style = "italic" if r.small else "normal"
    fig.text(fx(C2["rank"]), fy(yy), f"{i + 1}", fontsize=FS, va="center", ha="right", color=INK2)
    fig.text(fx(C2["code"]), fy(yy), r.code, fontsize=FS, va="center")
    fig.text(fx(C2["name"]), fy(yy), r["name"] + ("*" if r.small else ""), fontsize=FS, va="center", fontweight="bold",
             fontstyle=style)
    fig.text(fx(C2["prov"]), fy(yy), r.province, fontsize=FS - 0.4, va="center", color=INK2)
    ax.barh(i, r.pcc_day, 0.66, color=BAR, edgecolor="none")
    ax.text(r.pcc_day + 0.12, i, f"{r.pcc_day:.2f}", va="center", ha="left", fontsize=FS - 0.4, fontweight="bold",
            bbox=dict(facecolor=PANEL if i % 2 == 0 else "white", edgecolor="none", pad=0.6), zorder=5)
ax.axvline(PK_PCC, color=INK, lw=0.9, ls=(0, (3, 2)), zorder=4)
x_pk = C2["bar"][0] + PK_PCC / XMAX * (C2["bar"][1] - C2["bar"][0])   # label in the header row, above the line
fig.text(fx(x_pk), fy(TOP2 - 3.2), f"Pakistan {PK_PCC:.2f}", ha="center", va="center", fontsize=7.4, fontweight="bold")
ax.set_xticks(range(0, 13, 2), [f"${v}" for v in range(0, 13, 2)], fontsize=7)
ax.tick_params(length=0, colors=INK2)
ax.xaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True); ax.set_yticks([]); ax.patch.set_alpha(0)
for sp in ("top", "right", "left"):
    ax.spines[sp].set_visible(False)
ax.spines["bottom"].set_color(AXIS)
hi_, lo_ = R.iloc[0], R.iloc[-1]
fig.text(fx(LEFT), fy(TOP2 + n2 * ROW2 + 10),
         f"Per capita consumption ranges from ${lo_.pcc_day:.2f} a day in {lo_['name']} to ${hi_.pcc_day:.2f} in {hi_['name']} "
         f"(Pakistan ${PK_PCC:.2f}). {int((R.pcc_day > PK_PCC).sum())} of {n2} divisions are above the national figure.\n"
         "*  Sample of fewer than 300 households; estimates are indicative.  Consumption includes the value of own produce and "
         "owner-occupied housing.\nSource: Pakistan Bureau of Statistics, Household Integrated Economic Survey (HIES) 2024-25, "
         "30,123 households.",
         fontsize=7.4, color=INK2, va="top", linespacing=1.5)
sign(fig)
page2 = fig

from matplotlib.backends.backend_pdf import PdfPages            # noqa: E402
with PdfPages(FIG / "division_codes_population_classes.pdf") as pdf:
    pdf.savefig(page1)
    pdf.savefig(page2)
page1.savefig(FIG / "division_codes_population_classes.png", dpi=200)
page2.savefig(FIG / "division_codes_population_classes_page2.png", dpi=200)
print("wrote", FIG / "division_codes_population_classes.pdf", "(2 pages)")
