"""One-page A4: the urban areas of 10 large divisions ("Div 10") - table and three shares of Pakistan.

Div 10 = the 12 most populous divisions minus Dera Ghazi Khan and Malakand: Lahore, Karachi, Gujranwala, Faisalabad,
Multan, Bahawalpur, Rawalpindi, Hyderabad, Peshawar, Sargodha. URBAN areas only.

Table (one row per division's urban area, sorted by exact % MAC):
    % MAC  % of households in the middle and upper class (household consumption of $6 or more per person a day)
    PCC    consumption per person, $ a day = total household consumption / population
    TAC    total annual household consumption, $ billion a year
Three shares of all Pakistan (urban + rural), as defined by the user:
    % pop  Div 10 urban population / Pakistan population
    % MAC  Div 10 urban MAC population / Pakistan MAC population   (people; the household version is shown beside it)
    % TAC  Div 10 urban TAC / Pakistan TAC
Money in 2023 PPP dollars ($1 = Rs 67.96); consumption includes own produce, gifts, wages in kind and imputed rent.

Run from this folder:  python build_div10_urban_table.py
"""
import textwrap

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from food_data import FIG, RS_PER_USD23, TAB, W, d, est, hhsize

DIV10 = {25: "Lahore", 35: "Karachi", 24: "Gujranwala", 23: "Faisalabad", 27: "Multan", 29: "Bahawalpur",
         21: "Rawalpindi", 33: "Hyderabad", 14: "Peshawar", 22: "Sargodha"}
PROV_NAME = {1: "KP", 2: "Punjab", 3: "Sindh"}
DAYS = 365 / 12
SMALL_N = 300
pop_w = W * hhsize
exp_total = d.exp_per_person.to_numpy() * hhsize
mac = (d.cls >= 3).to_numpy()
urban = (d.region == "urban").to_numpy()
div = d.division.to_numpy()

# the definition must match the user's: top 12 by total population, minus D.G. Khan (28) and Malakand (11)
top12 = pd.Series(pop_w, index=div).groupby(level=0).sum().sort_values(ascending=False).index[:12].tolist()
assert set(top12) - {28, 11} == set(DIV10), sorted(top12)

in10 = urban & np.isin(div, list(DIV10))
ALL = np.ones(len(d), bool)


def tac_bn(mask):
    return (W[mask] * exp_total[mask]).sum() * 12 / RS_PER_USD23 / 1e9


def row(name, mask):
    v, lo, hi = est(mac, mask)
    return {"division": name, "sample_households": int(mask.sum()), "population (m)": pop_w[mask].sum() / 1e6,
            "% MAC (households)": v * 100, "MAC lo": lo * 100, "MAC hi": hi * 100,
            "PCC ($/day)": (W[mask] * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23,
            "TAC ($ bn/year)": tac_bn(mask)}


body = pd.DataFrame([row(f"{n} ({PROV_NAME[c // 10]})", urban & (div == c)) for c, n in DIV10.items()])
body = body.sort_values(["% MAC (households)", "PCC ($/day)"], ascending=False)
T = pd.concat([body, pd.DataFrame([row("Div 10, urban", in10), row("Urban Pakistan", urban), row("Pakistan", ALL)])],
              ignore_index=True)

SHARES = {
    "% pop": pop_w[in10].sum() / pop_w.sum() * 100,
    "% MAC (people)": pop_w[in10 & mac].sum() / pop_w[mac].sum() * 100,
    "% MAC (households)": W[in10 & mac].sum() / W[mac].sum() * 100,
    "% TAC": tac_bn(in10) / tac_bn(ALL) * 100,
}
assert abs(T.loc[T.division == "Div 10, urban", "TAC ($ bn/year)"].item() - body["TAC ($ bn/year)"].sum()) < 1e-6
T.to_csv(TAB / "div10_urban_table.csv", index=False, float_format="%.4f")
pd.Series(SHARES).to_csv(TAB / "div10_urban_shares.csv", header=["% of Pakistan"], float_format="%.4f")
pd.set_option("display.width", 200, "display.float_format", "{:,.2f}".format)
print(T.to_string(index=False)); print(pd.Series(SHARES).round(2).to_string())

# =============================================================================================== page (A4 portrait)
INK, INK2, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#c3c2b7", "#0d366b", "#f3f5f9"
URBAN_C = "#1c5cab"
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


def hline(y, colour, lw=0.9):
    fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(y)] * 2, color=colour, lw=lw))


text(LEFT, 14, "Urban Pakistan's 10 Largest Divisions (Div 10), 2024-25", fontsize=16, fontweight="bold", color=NAVY)
text(LEFT, 22.5, "Urban areas of Lahore, Karachi, Gujranwala, Faisalabad, Multan, Bahawalpur, Rawalpindi, Hyderabad, "
     "Peshawar and Sargodha\n(the 12 most populous divisions excluding Dera Ghazi Khan and Malakand).", fontsize=8.5,
     color=INK2, linespacing=1.45)

# ---- three shares of Pakistan
TY0, TH = 33, 33
tw = (RIGHT - LEFT - 2 * 5) / 3
tiles = [("% pop", f"{SHARES['% pop']:.2f}%", "of Pakistan's population", "Div 10 urban population ÷\nPakistan population"),
         ("% MAC", f"{SHARES['% MAC (people)']:.2f}%", "of Pakistan's middle & upper class",
          f"Div 10 urban MAC population ÷\nPakistan MAC population\n(households: {SHARES['% MAC (households)']:.2f}%)"),
         ("% TAC", f"{SHARES['% TAC']:.2f}%", "of Pakistan's consumption", "Div 10 urban annual consumption ÷\n"
          "Pakistan annual consumption")]
for k, (lab, big, what, how) in enumerate(tiles):
    x0 = LEFT + k * (tw + 5)
    fig.add_artist(plt.Rectangle((fx(x0), fy(TY0 + TH)), fx(tw), TH / H_MM, facecolor=PANEL, edgecolor="none"))
    fig.add_artist(plt.Rectangle((fx(x0), fy(TY0 + TH)), fx(1.4), TH / H_MM, facecolor=URBAN_C, edgecolor="none"))
    text(x0 + 5, TY0 + 5, lab, fontsize=9, fontweight="bold", color=INK2)
    text(x0 + 5, TY0 + 12.5, big, fontsize=21, fontweight="bold", color=NAVY)
    text(x0 + 5, TY0 + 19.5, what, fontsize=8, fontweight="bold", color=INK)
    text(x0 + 5, TY0 + 23, how, fontsize=7, color=INK2, va="top", linespacing=1.35)

# ---- table
COLS = [("Division (province)", None, LEFT + 2, "left"), ("% MAC", "% of households", 116, "right"),
        ("PCC", "$ per person a day", 154, "right"), ("TAC", "$ billion a year", RIGHT - 2, "right")]
HY = TY0 + TH + 12
text(LEFT, HY - 5.5, "Urban areas, ranked by % MAC", fontsize=11, fontweight="bold", color=NAVY)
for title, unit, x, ha in COLS:
    text(x, HY + 2, title, fontsize=10.5, fontweight="bold", color=INK2, ha=ha)
    if unit:
        text(x, HY + 6.8, unit, fontsize=8, color=INK2, ha=ha)
TOP, RH = HY + 10.5, 11.4
hline(TOP, NAVY, 1.0)
small = []
for i, r in T.iterrows():
    summary = i >= len(body)
    y = TOP + 1 + i * RH + (2.5 if summary else 0) + (i - len(body)) * 0 + RH / 2
    if summary:
        fill = {"Div 10, urban": "#d6e2f3", "Urban Pakistan": "#e3e8f0", "Pakistan": "#eceff4"}[r.division]
        fig.add_artist(plt.Rectangle((fx(LEFT), fy(y + RH / 2)), fx(RIGHT - LEFT), RH / H_MM, facecolor=fill,
                                     edgecolor="white", lw=1.2, zorder=-1))
    elif i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT), fy(y + RH / 2)), fx(RIGHT - LEFT), RH / H_MM, facecolor=PANEL,
                                     edgecolor="none", zorder=-1))
    is_small = (not summary) and r.sample_households < SMALL_N
    if is_small:
        small.append(f"{r.division.split(' (')[0]} ({r.sample_households} households)")
    c = NAVY if summary else INK
    mark = "*" if is_small else ""
    text(COLS[0][2], y, r.division + mark, fontsize=11.5, fontweight="bold", color=c, fontstyle="italic" if mark else "normal")
    text(COLS[1][2], y, f"{r['% MAC (households)']:.2f}%", fontsize=11.5, ha="right", color=c, fontweight="bold")
    text(COLS[2][2], y, f"${r['PCC ($/day)']:.2f}", fontsize=11.5, ha="right", color=c)
    text(COLS[3][2], y, f"${r['TAC ($ bn/year)']:.2f}", fontsize=11.5, ha="right", color=c,
         fontweight="bold" if summary else "normal")
END = TOP + 1 + len(T) * RH + 2.5 + 1
hline(END, NAVY, 1.0)

NOTES = ("Urban areas only; each division's figures cover its towns and cities. % MAC: households spending $6 or more per "
         "person a day (middle, upper-middle and upper class). PCC = total household consumption ÷ population; TAC = total "
         "household consumption over a year. Consumption includes own produce, gifts and imputed rent, in 2023 "
         f"purchasing-power-parity dollars ($1 = Rs {RS_PER_USD23:.2f}). The three shares compare Div 10's "
         "urban areas with all of Pakistan (urban and rural); the % MAC share counts people, with the household-based "
         "share in brackets. "
         + (f"*Fewer than {SMALL_N} sample households, indicative only: {'; '.join(small)}. " if small else "")
         + "Source: Pakistan Bureau of Statistics, HIES 2024-25 (30,123 households); author's calculations.")
NY = END + 5
hline(NY, AXIS, 0.7)
text(LEFT, NY + 2, "\n".join(textwrap.wrap(NOTES, 125)), fontsize=7.4, color=INK2, va="top", linespacing=1.5)
name = fig.text(fx(LEFT), fy(289), AUTHOR, fontsize=8.5, fontweight="bold", va="top")
fig.canvas.draw()
fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(289), f", {INSTITUTION}", fontsize=8.5, va="top")
fig.text(fx(RIGHT), fy(289), DATE, fontsize=8.5, va="top", ha="right")
fig.savefig(FIG / "div10_urban_table.pdf")
fig.savefig(FIG / "div10_urban_table.png", dpi=200)
print("wrote", FIG / "div10_urban_table.pdf", "| table ends", round(END, 1), "mm")
