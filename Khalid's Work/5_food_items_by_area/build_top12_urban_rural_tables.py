"""One-page A4: two tables (urban, rural) for Pakistan's 12 most populous divisions.

Columns: population (million), spending per person ($ a day), % of households in the middle and upper class (MAC,
$6 or more per person a day). Each table is sorted by its own exact % MAC (shown to two decimals), then by spending per
person. Same 12 divisions as build_top12_divisions_infographic.py (largest total population).

Unit: the household, weighted by the household weight; population = weight x household size (extrapolated population).
Spending per person = household consumption / population, including own produce, gifts and imputed rent.
Money in 2023 PPP dollars ($1 = Rs 67.96).

Run from this folder:  python build_top12_urban_rural_tables.py
"""
import textwrap

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from food_data import FIG, RS_PER_USD23, TAB, W, d, est, hhsize

DIVISION_NAMES = {11: "Malakand", 12: "Hazara", 13: "Mardan", 14: "Peshawar", 15: "Kohat", 16: "Bannu",
                  17: "Dera Ismail Khan", 21: "Rawalpindi", 22: "Sargodha", 23: "Faisalabad", 24: "Gujranwala",
                  25: "Lahore", 26: "Sahiwal", 27: "Multan", 28: "Dera Ghazi Khan", 29: "Bahawalpur", 31: "Larkana",
                  32: "Sukkur", 33: "Hyderabad", 34: "Mirpur Khas", 35: "Karachi", 36: "Shaheed Benazirabad",
                  41: "Quetta", 42: "Zhob", 43: "Sibi", 44: "Nasirabad", 45: "Kalat", 46: "Mekran", 47: "Rakhshan",
                  48: "Loralai", 61: "Islamabad"}
PROV_NAME = {1: "KP", 2: "Punjab", 3: "Sindh", 4: "Balochistan", 6: "Islamabad"}
DAYS = 365 / 12
SMALL_N = 300
pop_w = W * hhsize
exp_total = d.exp_per_person.to_numpy() * hhsize
mac = (d.cls >= 3).to_numpy()
urban = (d.region == "urban").to_numpy()

pop_div = pd.Series(pop_w, index=d.division).groupby(level=0).sum().sort_values(ascending=False)
TOP = pop_div.index[:12].tolist()


def table(area_mask, area_name):
    rows = []
    for code in TOP + ["Pakistan"]:
        mask = area_mask & (np.ones(len(d), bool) if code == "Pakistan" else (d.division == code).to_numpy())
        name = "Pakistan" if code == "Pakistan" else f"{DIVISION_NAMES[code]} ({PROV_NAME[code // 10]})"
        v, lo, hi = est(mac, mask)
        rows.append({"area": area_name, "division": name, "sample_households": int(mask.sum()),
                     "population (m)": pop_w[mask].sum() / 1e6,
                     "spending per person ($/day)": (W[mask] * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23,
                     "% households MAC": v * 100, "MAC lo": lo * 100, "MAC hi": hi * 100})
    t = pd.DataFrame(rows)
    body = t[t.division != "Pakistan"].sort_values(["% households MAC", "spending per person ($/day)"], ascending=False)
    return pd.concat([body, t[t.division == "Pakistan"]], ignore_index=True)


U, R = table(urban, "Urban"), table(~urban, "Rural")
pd.concat([U, R]).to_csv(TAB / "top12_divisions_urban_rural.csv", index=False, float_format="%.3f")
pd.set_option("display.width", 200, "display.float_format", "{:,.2f}".format)
print(U.to_string(index=False)); print(R.to_string(index=False))

# ---- one table: rows = divisions (largest total population first), columns = population and spending, urban | rural
B = (U.set_index("division")[["population (m)", "spending per person ($/day)", "sample_households"]]
     .join(R.set_index("division")[["population (m)", "spending per person ($/day)", "sample_households"]],
           lsuffix=" urban", rsuffix=" rural"))
body = B.drop(index="Pakistan")
body = body.loc[(body["population (m) urban"] + body["population (m) rural"]).sort_values(ascending=False).index]
B = pd.concat([body, B.loc[["Pakistan"]]])
B.to_csv(TAB / "top12_divisions_urban_rural_one_table.csv", float_format="%.3f")

# =============================================================================================== page (A4 portrait)
INK, INK2, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#c3c2b7", "#0d366b", "#f3f5f9"
URBAN_C, RURAL_C = "#1c5cab", "#3f8a3a"                         # same urban / rural colours as the rural-urban infographic
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "1 Dec 2026"
plt.rcParams.update({"font.family": "Segoe UI", "text.color": INK, "text.parse_math": False, "pdf.fonttype": 42})
W_MM, H_MM = 210, 297
fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
fx = lambda mm: mm / W_MM
fy = lambda mm: 1 - mm / H_MM
LEFT, RIGHT = 16, 194


def text(x, y, s, **kw):
    kw.setdefault("va", "center")
    return fig.text(fx(x), fy(y), s, **kw)


def hline(y, colour, lw=0.9, x0=LEFT, x1=RIGHT):
    fig.add_artist(plt.Line2D([fx(x0), fx(x1)], [fy(y)] * 2, color=colour, lw=lw))


text(LEFT, 14, "Pakistan's 12 Largest Divisions: Urban and Rural, 2024-25", fontsize=16, fontweight="bold", color=NAVY)
text(LEFT, 22.5, "Population and spending per person in the urban and rural areas of the 12 most populous divisions, "
     "side by side.\nDivisions are listed from the largest total population.", fontsize=8.5, color=INK2, linespacing=1.45)

# column positions (right edges of the numbers) and group spans
X = {"pop_u": 104, "pop_r": 128, "pcc_u": 162, "pcc_r": 188}
GROUPS_ = [("Population", "million", 84, 130), ("Spending per person", "$ a day", 142, 190)]
HTOP = 42
FS = 12.5                                                         # table text size: the table fills the page
for title, unit, x0, x1 in GROUPS_:
    text((x0 + x1) / 2, HTOP, title, fontsize=12.5, fontweight="bold", color=NAVY, ha="center")
    text((x0 + x1) / 2, HTOP + 5.6, unit, fontsize=9.5, color=INK2, ha="center")
    hline(HTOP + 9, AXIS, 0.7, x0, x1)
for key, lab, col in [("pop_u", "Urban", URBAN_C), ("pop_r", "Rural", RURAL_C), ("pcc_u", "Urban", URBAN_C), ("pcc_r", "Rural", RURAL_C)]:
    text(X[key], HTOP + 14, lab, fontsize=11.5, fontweight="bold", color=col, ha="right")
text(LEFT + 2, HTOP + 14, "Division (province)", fontsize=11.5, fontweight="bold", color=INK2)
TY, RH = HTOP + 18.5, 14.2
hline(TY, NAVY, 1.0)
small_cells = []
for i, (div_name, r) in enumerate(B.iterrows()):
    total = div_name == "Pakistan"
    y = TY + 1.2 + i * RH + (2.0 if total else 0) + RH / 2
    if total or i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT), fy(y + RH / 2)), fx(RIGHT - LEFT), RH / H_MM,
                                     facecolor="#e3e8f0" if total else PANEL, edgecolor="none", zorder=-1))
    c = NAVY if total else INK
    text(LEFT + 2, y, div_name, fontsize=FS, fontweight="bold", color=c)
    for key, col, fmt in [("pop_u", "population (m) urban", "{:.2f}"), ("pop_r", "population (m) rural", "{:.2f}"),
                          ("pcc_u", "spending per person ($/day) urban", "${:.2f}"),
                          ("pcc_r", "spending per person ($/day) rural", "${:.2f}")]:
        area = "urban" if key.endswith("_u") else "rural"
        small = (not total) and r[f"sample_households {area}"] < SMALL_N
        if small and key.startswith("pcc"):
            small_cells.append(f"{div_name.split(' (')[0]} {area} ({int(r[f'sample_households {area}'])} households)")
        mark = "*" if (small and key.startswith("pcc")) else ""
        text(X[key] + (1.6 if mark else 0), y, fmt.format(r[col]) + mark, fontsize=FS, ha="right", color=c,
             fontweight="bold" if (total or key.startswith("pcc")) else "normal", fontstyle="italic" if mark else "normal")
END = TY + 1.2 + len(B) * RH + 2.0 + 1.0
hline(END, NAVY, 1.0)
for x in (137, ):                                                 # light divider between the two groups
    fig.add_artist(plt.Line2D([fx(x)] * 2, [fy(HTOP - 3), fy(END)], color=AXIS, lw=0.6))

NOTES = ("Divisions: the 12 with the largest total population (71% of Pakistan's population). Population is the survey "
         "estimate for 2024-25. Spending per person = household consumption ÷ population, including own produce, gifts and "
         f"imputed rent, in 2023 purchasing-power-parity dollars ($1 = Rs {RS_PER_USD23:.2f}). "
         + (f"*Fewer than {SMALL_N} sample households, indicative only: {'; '.join(small_cells)}. " if small_cells else "")
         + "Source: Pakistan Bureau of Statistics, HIES 2024-25 (30,123 households); author's calculations.")
NY = END + 5
hline(NY, AXIS, 0.7)
text(LEFT, NY + 2, "\n".join(textwrap.wrap(NOTES, 125)), fontsize=7.6, color=INK2, va="top", linespacing=1.5)
name = fig.text(fx(LEFT), fy(289), AUTHOR, fontsize=8.5, fontweight="bold", va="top")
fig.canvas.draw()
fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(289), f", {INSTITUTION}", fontsize=8.5, va="top")
fig.text(fx(RIGHT), fy(289), DATE, fontsize=8.5, va="top", ha="right")
fig.savefig(FIG / "top12_divisions_urban_rural_tables.pdf")
fig.savefig(FIG / "top12_divisions_urban_rural_tables.png", dpi=200)
print("wrote", FIG / "top12_divisions_urban_rural_tables.pdf", "| table ends at", round(END, 1), "mm")

