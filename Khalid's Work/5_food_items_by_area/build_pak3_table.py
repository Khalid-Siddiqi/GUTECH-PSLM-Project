"""Two-page A4: a group of large urban divisions (Div 10 or Div 5) and Pakistan in three parts ("Pak3").

Pak3 columns (they add up to Pakistan, shown as a fourth reference column):
    Div 10       urban areas of Lahore, Karachi, Gujranwala, Faisalabad, Multan, Bahawalpur, Rawalpindi, Hyderabad,
                 Peshawar, Sargodha (12 most populous divisions minus D.G. Khan and Malakand)
    Other urban  urban areas of all other divisions
    Rural        all rural areas
Rows: Pop, %Pop, TAC, %TAC, PCC, %MAC, % of total MAC, Dur5 (car, motorbike, smartphone, fridge, washing machine), Eat.
Definitions: see ../ABBREVIATIONS.md. Unit: the household (household weight); population = weight x household size.

Run from this folder:  python build_pak3_table.py      (Div 10)
                       python build_pak3_table.py 5    (Div 5)
"""
import textwrap

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from food_data import FIG, RS_PER_USD23, TAB, WORK, W, d, est, hhsize, rs

import sys

# which group: "Div 10" (default) or "Div 5"; run  python build_pak3_table.py 5  for Div 5
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
GROUP_DEF = {
    10: {"codes": [25, 35, 24, 23, 27, 29, 21, 33, 14, 22],
         "title": "Urban Pakistan's 10 Largest Divisions (Div 10), 2024-25",
         "desc": "Urban areas of Lahore, Karachi, Gujranwala, Faisalabad, Multan, Bahawalpur, Rawalpindi, Hyderabad, "
                 "Peshawar and Sargodha\n(the 12 most populous divisions excluding Dera Ghazi Khan and Malakand).",
         "out": "pak3_table"},
    5: {"codes": [35, 25, 24, 21, 23],
        "title": "Pakistan's 5 Major Urban Areas (2024-25)",
        # checked (2 Dec 2026): across ALL divisions these five have the highest urban consumption per person among
        # divisions with at least 300 urban sample households. Islamabad (91), Hazara (271) and Larkana (236) rank
        # higher on the raw estimate but have fewer than 300; the page-1 notes say so. Re-checked below on every run.
        "desc": "Urban households in the 5 divisions with the highest per capita consumption in Pakistan.",
        "out": "Pakistan_5_Major_Urban_Areas_2024-25"},
}
CFG = GROUP_DEF[N]
G = f"Div {N}"                                                   # internal key; the Div 5 document never shows it
# wording shown on the page. The Div 5 document must not mention "Div 5" or "Div 10" anywhere (user request).
DISP = {
    10: {"col": "Div 10", "total": "Div 10, Urban", "section": "Div 10 by Division: Urban Areas, Ranked by % MAC",
         "card_pop": "Div 10 urban population", "card_mac": "Div 10 urban MAC population",
         "card_tac": "Div 10 urban annual consumption", "name": "Div 10's urban areas", "p2": "Div 10 urban areas",
         "note2": "Div 10: urban areas of the 10 divisions on page 1.", "ref10": None},
    5: {"col": "5 Major\nUrban Areas", "total": "5 Major Urban Areas, Total",
        "section": "Urban Households in the 5 Highest Per Capita Consumption Divisions",
        "card_pop": "Population of the 5 urban areas", "card_mac": "MAC population of the 5 urban areas",
        "card_tac": "Annual consumption of the 5 urban areas", "name": "the 5 major urban areas",
        "p2": "The 5 major urban areas", "note2": "5 major urban areas: the urban areas of the 5 divisions on page 1.",
        "ref10": "10 Largest Urban Divisions"},
}[N]

DIVSET = CFG["codes"]
DAYS = 365 / 12
pop_w = W * hhsize
exp_total = d.exp_per_person.to_numpy() * hhsize
mac = (d.cls >= 3).to_numpy()
urban = (d.region == "urban").to_numpy()
in10 = urban & np.isin(d.division.to_numpy(), DIVSET)
PAK3 = {G: in10, "Other urban": urban & ~in10, "Rural": ~urban}
COLS = PAK3 | {"Pakistan": np.ones(len(d), bool)}
assert (sum(m.astype(int) for m in PAK3.values()) == 1).all()          # the three parts cover every household once

m = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False).set_index("hhcode").reindex(d.hhcode)
assert (m.weight.to_numpy() == W).all()
has = lambda cols: (m[cols].fillna(0).sum(axis=1) > 0).to_numpy()
DUR5 = {"Car": has(["own_car"]), "Motorbike": has(["own_motorcycle", "own_scooter"]),
        "Smartphone": (m.n_own_smartphone.fillna(0) > 0).to_numpy(),
        "Fridge": has(["own_refrigerator", "own_freezer"]), "Washing machine": has(["own_washing_machine"])}
eat_usd_pp = rs["Eating out & takeaway"].to_numpy() / RS_PER_USD23 / hhsize   # 2023 PPP $ per person per month


def tac_bn(mask):
    return (W[mask] * exp_total[mask]).sum() * 12 / RS_PER_USD23 / 1e9


tot_pop, tot_tac, tot_mac_pop, tot_mac_hh = pop_w.sum(), tac_bn(np.ones(len(d), bool)), pop_w[mac].sum(), W[mac].sum()
R = {}
for c, mask in COLS.items():
    R[c] = {"Pop": pop_w[mask].sum() / 1e6,
            "%Pop": pop_w[mask].sum() / tot_pop * 100,
            "TAC": tac_bn(mask),
            "%TAC": tac_bn(mask) / tot_tac * 100,
            "PCC": (W[mask] * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23,
            "%MAC": est(mac, mask)[0] * 100,
            "% of total MAC": pop_w[mask & mac].sum() / tot_mac_pop * 100,
            "% of total MAC (households)": W[mask & mac].sum() / tot_mac_hh * 100,
            **{f"Dur5: {k}": est(v, mask)[0] * 100 for k, v in DUR5.items()},
            "Eat": est(eat_usd_pp, mask)[0],
            "households (m)": W[mask].sum() / 1e6, "sample households": int(mask.sum())}
T = pd.DataFrame(R)
for share in ["%Pop", "%TAC", "% of total MAC", "% of total MAC (households)"]:
    assert abs(T.loc[share, list(PAK3)].sum() - 100) < 1e-6, share
assert abs(T.loc["TAC", list(PAK3)].sum() - T.loc["TAC", "Pakistan"]) < 1e-6
T.to_csv(TAB / f"{CFG['out']}.csv", float_format="%.4f")
pd.set_option("display.width", 200, "display.float_format", "{:,.2f}".format)
print(T.to_string())

# ---- Div 10 by division (urban areas), ranked by exact % MAC
DIV_NAME = {25: "Lahore", 35: "Karachi", 24: "Gujranwala", 23: "Faisalabad", 27: "Multan", 29: "Bahawalpur",
            21: "Rawalpindi", 33: "Hyderabad", 14: "Peshawar", 22: "Sargodha"}
PROV = {1: "KP", 2: "Punjab", 3: "Sindh"}
SMALL_N = 300
rows = []
for c in DIVSET:
    mask = urban & (d.division == c).to_numpy()
    rows.append({"division": f"{DIV_NAME[c]} ({PROV[c // 10]})", "sample households": int(mask.sum()),
                 "%MAC": est(mac, mask)[0] * 100,
                 "PCC": (W[mask] * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23,
                 "TAC": tac_bn(mask)})
D10 = pd.DataFrame(rows).sort_values(["%MAC", "PCC"], ascending=False).reset_index(drop=True)
assert abs(D10.TAC.sum() - T.loc["TAC", G]) < 1e-6          # the rows add up to the Div 10 column
D10.to_csv(TAB / f"div{N}_by_division.csv", index=False, float_format="%.4f")
print(D10.to_string(index=False))


def summary(mask):
    """% MAC (households), PCC ($ a day) and TAC ($ bn a year) for any group of households."""
    return (est(mac, mask)[0] * 100, (W[mask] * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23,
            tac_bn(mask))


# reference rows under the group total on page 1 (Div 5 only; for Div 10 the page is already full)
REF_ROWS = []
if N == 5:
    in10_full = urban & np.isin(d.division.to_numpy(), GROUP_DEF[10]["codes"])
    REF_ROWS = [(DISP["ref10"], *summary(in10_full)), ("Urban Pakistan", *summary(urban)),
                ("Pakistan", *summary(np.ones(len(d), bool)))]
    assert abs(REF_ROWS[2][3] - T.loc["TAC", "Pakistan"]) < 1e-6
    # the subtitle claims these are Pakistan's 5 highest per capita consumption divisions (urban areas): rank ALL
    # divisions with at least SMALL_N urban sample households; the notes name the smaller ones that rank higher
    div_all = d.division.to_numpy()
    n_urb = {c: int((urban & (div_all == c)).sum()) for c in np.unique(div_all[urban])}
    pcc_all = {c: summary(urban & (div_all == c))[1] for c in n_urb}
    ranked = [c for c in sorted(pcc_all, key=pcc_all.get, reverse=True) if n_urb[c] >= SMALL_N]
    assert set(ranked[:5]) == set(DIVSET), (ranked[:5], pcc_all)
    cut = min(pcc_all[c] for c in DIVSET)
    above = sorted([c for c in pcc_all if n_urb[c] < SMALL_N and pcc_all[c] > cut], key=lambda c: -pcc_all[c])
    SMALL_NAMES = {61: "Islamabad", 12: "Hazara", 31: "Larkana"}
    assert set(above) <= set(SMALL_NAMES), above
    names = [SMALL_NAMES[c] for c in above]
    RANK_NOTE = (f"The 5 divisions are ranked among all divisions with at least {SMALL_N} urban sample households; "
                 f"{', '.join(names[:-1])} and {names[-1]} have fewer and are not ranked. ") if names else ""

# =============================================================================================== pages (A4 portrait, 2 pages)
from matplotlib.backends.backend_pdf import PdfPages               # noqa: E402

INK, INK2, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#c3c2b7", "#0d366b", "#f3f5f9"
HEAD_C = {G: "#0d366b", "Other urban": "#1c5cab", "Rural": "#3f8a3a", "Pakistan": "#52514e"}
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "2 Dec 2026"
plt.rcParams.update({"font.family": "Segoe UI", "text.color": INK, "text.parse_math": False, "pdf.fonttype": 42})
W_MM, H_MM = 210, 297
fx = lambda mm: mm / W_MM
fy = lambda mm: 1 - mm / H_MM
LEFT, RIGHT = 16, 194
RATE = f"$1 = Rs {RS_PER_USD23:.2f}"
SOURCE = ("Source: Pakistan Bureau of Statistics, Household Integrated Economic Survey (HIES) 2024-25, 30,123 households; "
          "author's calculations.")


def new_page():
    return plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))


def text(fig, x, y, s, **kw):
    kw.setdefault("va", "center")
    return fig.text(fx(x), fy(y), s, **kw)


def hline(fig, y, colour, lw=0.9, x0=LEFT, x1=RIGHT):
    fig.add_artist(plt.Line2D([fx(x0), fx(x1)], [fy(y)] * 2, color=colour, lw=lw))


def band(fig, y, h, colour):
    fig.add_artist(plt.Rectangle((fx(LEFT), fy(y + h)), fx(RIGHT - LEFT), h / H_MM, facecolor=colour, edgecolor="none",
                                 zorder=-1))


def footer(fig, notes, y_notes, page):
    hline(fig, y_notes, AXIS, 0.7)
    text(fig, LEFT, y_notes + 2, "\n".join(textwrap.wrap(notes, 128)), fontsize=7, color=INK2, va="top", linespacing=1.5)
    name = fig.text(fx(LEFT), fy(289), AUTHOR, fontsize=8.5, fontweight="bold", va="top")
    fig.canvas.draw()
    fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(289), f", {INSTITUTION}", fontsize=8.5, va="top")
    fig.text(fx(RIGHT), fy(289), f"{DATE}   ·   page {page} of 2", fontsize=8.5, va="top", ha="right")


# ------------------------------------------------------------------------------- page 1: Div 10
p1 = new_page()
text(p1, LEFT, 14, CFG["title"], fontsize=16, fontweight="bold", color=NAVY)
text(p1, LEFT, 22.5, CFG["desc"], fontsize=8.5, color=INK2, linespacing=1.45)
TY0, TH = 32 - 4.4 * (1 - CFG["desc"].count("\n")), 31          # cards move up one line when the subtitle is one line
tw = (RIGHT - LEFT - 2 * 5) / 3
tiles = [("% pop", f"{T.loc['%Pop', G]:.2f}%", "of Pakistan's population", f"{DISP['card_pop']} ÷\nPakistan population"),
         ("% MAC", f"{T.loc['% of total MAC', G]:.2f}%", "of Pakistan's middle & upper class",
          f"{DISP['card_mac']} ÷\nPakistan MAC population\n(households: {T.loc['% of total MAC (households)', G]:.2f}%)"),
         ("% TAC", f"{T.loc['%TAC', G]:.2f}%", "of Pakistan's consumption",
          f"{DISP['card_tac']} ÷\nPakistan annual consumption")]
for k_, (lab, big, what, how) in enumerate(tiles):
    x0 = LEFT + k_ * (tw + 5)
    p1.add_artist(plt.Rectangle((fx(x0), fy(TY0 + TH)), fx(tw), TH / H_MM, facecolor=PANEL, edgecolor="none"))
    p1.add_artist(plt.Rectangle((fx(x0), fy(TY0 + TH)), fx(1.4), TH / H_MM, facecolor=HEAD_C["Other urban"], edgecolor="none"))
    text(p1, x0 + 5, TY0 + 5, lab, fontsize=9, fontweight="bold", color=INK2)
    text(p1, x0 + 5, TY0 + 12.3, big, fontsize=20, fontweight="bold", color=NAVY)
    text(p1, x0 + 5, TY0 + 19, what, fontsize=8, fontweight="bold")
    text(p1, x0 + 5, TY0 + 22.3, how, fontsize=6.9, color=INK2, va="top", linespacing=1.3)

# division table
S0 = TY0 + TH + 10
text(p1, LEFT, S0, DISP["section"], fontsize=11.5, fontweight="bold", color=NAVY)
C1 = [("Division (Province)", None, LEFT + 2, "left"), ("% MAC", "% of households", 112, "right"),
      ("PCC", "$ per person a day", 152, "right"), ("TAC", "$ billion a year", RIGHT - 2, "right")]
HY = S0 + 9
for title, unit, x, ha in C1:
    text(p1, x, HY, title, fontsize=10, fontweight="bold", color=INK2, ha=ha)
    if unit:
        text(p1, x, HY + 4.6, unit, fontsize=7.6, color=INK2, ha=ha)
TOP, RH1 = HY + 8, 13.2
hline(p1, TOP, NAVY, 1.0)
small = []
for i, r in D10.iterrows():
    y = TOP + 0.8 + i * RH1
    if i % 2 == 0:
        band(p1, y, RH1, PANEL)
    is_small = r["sample households"] < SMALL_N
    if is_small:
        small.append(f"{r.division.split(' (')[0]} ({r['sample households']} households)")
    mark = "*" if is_small else ""
    yc = y + RH1 / 2
    text(p1, C1[0][2], yc, r.division + mark, fontsize=11, fontweight="bold", fontstyle="italic" if mark else "normal")
    text(p1, C1[1][2], yc, f"{r['%MAC']:.2f}%", fontsize=11, ha="right", fontweight="bold")
    text(p1, C1[2][2], yc, f"${r.PCC:.2f}", fontsize=11, ha="right")
    text(p1, C1[3][2], yc, f"${r.TAC:.2f}", fontsize=11, ha="right")
yt = TOP + 0.8 + len(D10) * RH1 + 1.5                              # Div 10 total, matching the cards and page 2
band(p1, yt, RH1, "#d6e2f3")
for x, s, ha in [(C1[0][2], DISP["total"], "left"), (C1[1][2], f"{T.loc['%MAC', G]:.2f}%", "right"),
                 (C1[2][2], f"${T.loc['PCC', G]:.2f}", "right"), (C1[3][2], f"${T.loc['TAC', G]:.2f}", "right")]:
    text(p1, x, yt + RH1 / 2, s, fontsize=11, fontweight="bold", color=NAVY, ha=ha)
END1 = yt + RH1 + 0.8
if REF_ROWS:                                                     # for comparison: Div 10, urban Pakistan, Pakistan
    yr = END1 + 2
    text(p1, LEFT + 2, yr + 2.5, "For Comparison", fontsize=8, fontweight="bold", color=INK2)
    yr += 5
    for j, (lab, v_mac, v_pcc, v_tac) in enumerate(REF_ROWS):
        band(p1, yr, RH1, "#eceff4" if j % 2 == 0 else "#f6f7fa")
        for x, s, ha in [(C1[0][2], lab, "left"), (C1[1][2], f"{v_mac:.2f}%", "right"),
                         (C1[2][2], f"${v_pcc:.2f}", "right"), (C1[3][2], f"${v_tac:.2f}", "right")]:
            text(p1, x, yr + RH1 / 2, s, fontsize=10.5, color=INK2, ha=ha, fontweight="bold" if x == C1[0][2] else "normal")
        yr += RH1
    END1 = yr + 0.8
hline(p1, END1, NAVY, 1.0)
NOTES1 = ("Urban areas only. % MAC (middle and upper class): share of households spending $6 or more per person a day "
          "(middle, upper-middle and upper classes). PCC (per capita consumption) = household consumption ÷ population ÷ 365. "
          "TAC (total annual consumption) = household consumption over a year. Both include own produce, gifts and imputed "
          f"rent, in 2023 purchasing power parity (PPP) dollars ({RATE}). The three shares compare {DISP['name']} with all "
          "of Pakistan; the middle and upper class share counts people, with the household-based share in brackets. "
          + (RANK_NOTE if N == 5 else "")
          + (f"*Fewer than {SMALL_N} sample households, indicative only: {'; '.join(small)}. " if small else "")
          + SOURCE)
footer(p1, NOTES1, END1 + 6, 1)

# ------------------------------------------------------------------------------- page 2: Pak3
p2 = new_page()
text(p2, LEFT, 14, "Pakistan Household Profile by Urban Concentration (2024-25)", fontsize=16, fontweight="bold", color=NAVY)
text(p2, LEFT, 22.5, f"{DISP['p2']}, all other urban areas and rural Pakistan: population, consumption, middle and "
     "upper class,\nownership of five durable goods and eating out. The three parts add up to Pakistan.", fontsize=8.5,
     color=INK2, linespacing=1.45)
XC = {G: 113, "Other urban": 140, "Rural": 167, "Pakistan": 194}   # right edge of each column; 3 mm gaps
HY2 = 37
for c, x in XC.items():
    p2.add_artist(plt.Rectangle((fx(x - 24), fy(HY2 + 5.5)), fx(24), 11 / H_MM, facecolor=HEAD_C[c], edgecolor="none"))
    label_ = DISP["col"] if c == G else {"Other urban": "Other Urban"}.get(c, c)   # Title Case in headers
    text(p2, x - 12, HY2, label_, fontsize=10 if "\n" not in label_ else 8.6, fontweight="bold", color="white",
         ha="center", linespacing=1.1)
text(p2, LEFT + 1, HY2, "Indicator", fontsize=10, fontweight="bold", color=INK2)
ROWS = [("POPULATION", None, None),
        ("Pop", "Population (million)", "{:.2f}"),
        ("%Pop", "Share of Pakistan's Population (%)", "{:.2f}%"),
        ("CONSUMPTION", None, None),
        ("TAC", "Total Annual Consumption ($ billion)", "${:.2f}"),
        ("%TAC", "Share of Pakistan's Consumption (%)", "{:.2f}%"),
        ("PCC", "Consumption per Person ($ a day)", "${:.2f}"),
        ("MIDDLE & UPPER CLASS (MAC)", None, None),
        ("%MAC", "Households That Are MAC (%)", "{:.2f}%"),
        ("% of total MAC", "Share of Pakistan's MAC Population (%)", "{:.2f}%"),
        ("DUR5: % OF HOUSEHOLDS OWNING", None, None),
        ("Dur5: Car", "Car", "{:.2f}%"),
        ("Dur5: Motorbike", "Motorbike", "{:.2f}%"),
        ("Dur5: Smartphone", "Smartphone", "{:.2f}%"),
        ("Dur5: Fridge", "Fridge", "{:.2f}%"),
        ("Dur5: Washing machine", "Washing Machine", "{:.2f}%"),
        ("EATING OUT", None, None),
        ("Eat", "Eating Out per Person ($ a month)", "${:.2f}")]
y = HY2 + 9.5
RH, GH = 10.9, 7.6
k = 0
for key, label, fmt in ROWS:
    if label is None:                                             # group heading
        y += 1.5
        text(p2, LEFT + 1, y + GH / 2, key, fontsize=8, fontweight="bold", color=INK2)
        hline(p2, y + GH, AXIS, 0.6)
        y += GH
        k = 0
        continue
    if k % 2 == 0:
        band(p2, y, RH, PANEL)
    text(p2, LEFT + 2, y + RH / 2 - 1.3, label, fontsize=10, fontweight="bold")
    text(p2, LEFT + 2, y + RH / 2 + 2.6, "Dur5" if key.startswith("Dur5") else key, fontsize=7, color=INK2)
    for c, x in XC.items():
        text(p2, x - 1.5, y + RH / 2, fmt.format(T.loc[key, c]), fontsize=10.5, ha="right",
             color=NAVY if c == "Pakistan" else INK, fontweight="bold" if c == "Pakistan" else "normal")
    y += RH
    k += 1
END2 = y + 1
hline(p2, END2, NAVY, 1.0)
NOTES2 = (f"{DISP['note2']} Other urban: urban areas of all other divisions. Rural: all "
          "rural areas. Pop: population. TAC (total annual consumption) and PCC (per capita consumption) include own "
          "produce, gifts and imputed rent, in 2023 purchasing power parity (PPP) dollars "
          f"({RATE}); PCC = TAC ÷ population ÷ 365. MAC (middle and upper class): households spending $6 or more per "
          "person a day. % of total MAC counts people in middle and upper class households (by households: "
          + ", ".join(f"{DISP['col'].replace(chr(10), ' ') if c == G else c} "
                      f"{T.loc['% of total MAC (households)', c]:.2f}%" for c in PAK3)
          + "). Dur5 (five durable goods): % of households where any member owns the item (motorbike includes scooter; "
          "fridge includes freezer). Eat (eating out): meals, snacks and drinks bought outside the home, per person per "
          "month, in 2023 PPP dollars. " + SOURCE)
footer(p2, NOTES2, END2 + 5, 2)

if N == 5:                                                       # the Div 5 document must not say "Div 5" / "Div 10"
    shown = [t.get_text() for f in (p1, p2) for t in f.texts]
    import re
    leaks = [s for s in shown if re.search(r"\bDiv\s*\d", s)]     # "Div 5", "Div 10" (not "Division")
    assert not leaks, leaks
p1.savefig(FIG / f"{CFG['out']}.png", dpi=200)
p2.savefig(FIG / f"{CFG['out']}_page2.png", dpi=200)
try:
    with PdfPages(FIG / f"{CFG['out']}.pdf") as pdf:
        pdf.savefig(p1)
        pdf.savefig(p2)
    print("wrote", FIG / f"{CFG['out']}.pdf", "(2 pages) | page 1 table ends", round(END1, 1), "mm; page 2 ends", round(END2, 1), "mm")
except PermissionError:                                          # the PDF is open in a viewer (Windows locks it)
    print(f"PNGs written; close {CFG['out']}.pdf in your PDF viewer and run again to update the PDF")

