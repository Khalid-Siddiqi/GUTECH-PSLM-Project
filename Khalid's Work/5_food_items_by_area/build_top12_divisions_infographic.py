"""One-page A4 infographic: Pakistan's 12 most populous divisions (whole division, urban and rural).

Table:  population, urban and rural population, consumption per person ($ a day), % of households in the
        middle and upper classes (MAC: consumption of $6 or more per person a day), eating out ($ per person a month).
Charts: % of households owning nine durable goods (definitions as in Experiment 3).

Unit: the household, weighted by the household weight. Population (weight x household size) is shown only as the
extrapolated population. Money in 2023 PPP dollars ($1 = Rs 67.96). Consumption includes own produce, gifts,
wages in kind and imputed rent.

Run from this folder:  python build_top12_divisions_infographic.py
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from food_data import FIG, RS_PER_USD23, TAB, WORK, W, d, est, hhsize, rs

DIVISION_NAMES = {11: "Malakand", 12: "Hazara", 13: "Mardan", 14: "Peshawar", 15: "Kohat", 16: "Bannu",
                  17: "Dera Ismail Khan", 21: "Rawalpindi", 22: "Sargodha", 23: "Faisalabad", 24: "Gujranwala",
                  25: "Lahore", 26: "Sahiwal", 27: "Multan", 28: "Dera Ghazi Khan", 29: "Bahawalpur", 31: "Larkana",
                  32: "Sukkur", 33: "Hyderabad", 34: "Mirpur Khas", 35: "Karachi", 36: "Shaheed Benazirabad",
                  41: "Quetta", 42: "Zhob", 43: "Sibi", 44: "Nasirabad", 45: "Kalat", 46: "Mekran", 47: "Rakhshan",
                  48: "Loralai", 61: "Islamabad"}
PROV_NAME = {1: "KP", 2: "Punjab", 3: "Sindh", 4: "Balochistan", 6: "Islamabad"}
DAYS = 365 / 12
pop_w = W * hhsize
urban = (d.region == "urban").to_numpy()

# ----------------------------------------------------------------------------------------------- the 12 divisions
pop_div = pd.Series(pop_w, index=d.division).groupby(level=0).sum().sort_values(ascending=False)
TOP = pop_div.index[:12].tolist()
names = [DIVISION_NAMES[c] for c in TOP]
SHARE_OF_PK = pop_div.iloc[:12].sum() / pop_div.sum() * 100
GROUPS = {DIVISION_NAMES[c]: (d.division == c).to_numpy() for c in TOP} | {"Pakistan": np.ones(len(d), bool)}

# ----------------------------------------------------------------------------------------------- durables (as Experiment 3)
m = pd.read_csv(WORK / "0_household_master/outputs/household_master.csv", low_memory=False).set_index("hhcode").reindex(d.hhcode)
assert (m.weight.to_numpy() == W).all()
has = lambda cols: (m[cols].fillna(0).sum(axis=1) > 0).to_numpy()
DURABLES = {
    "Smartphone & internet": (m.n_own_smartphone.fillna(0) > 0).to_numpy(),
    "TV": has(["own_television", "own_lcd_led"]),
    "Fridge": has(["own_refrigerator", "own_freezer"]),
    "Washing machine": has(["own_washing_machine"]),
    "Motorcycle": has(["own_motorcycle", "own_scooter"]),
    "Solar panel": has(["own_solar_panel"]),
    "Air conditioner": has(["own_air_conditioner"]),
    "Laptop or computer": ((m.s5m1q115a == 1) | (m.s5m1q116a == 1)).to_numpy(),
    "Car": has(["own_car"]),
}

# ----------------------------------------------------------------------------------------------- estimates
exp_total = d.exp_per_person.to_numpy() * hhsize
mac = (d.cls >= 3).to_numpy()                                   # middle, upper-middle, upper: $6+ per person a day
eat_pp_usd = rs["Eating out & takeaway"].to_numpy() / RS_PER_USD23 / hhsize
rows = []
for g, mask in GROUPS.items():
    row = {"division": g, "province": PROV_NAME[TOP[names.index(g)] // 10] if g in names else "",
           "sample_households": int(mask.sum()),
           "population (m)": pop_w[mask].sum() / 1e6,
           "urban population (m)": pop_w[mask & urban].sum() / 1e6,
           "rural population (m)": pop_w[mask & ~urban].sum() / 1e6,
           "households (m)": W[mask].sum() / 1e6,
           "consumption per person ($/day)": (W[mask] * exp_total[mask]).sum() / pop_w[mask].sum() / DAYS / RS_PER_USD23}
    row["% urban"] = row["urban population (m)"] / row["population (m)"] * 100
    row["% households MAC ($6+)"], row["MAC lo"], row["MAC hi"] = (v * 100 for v in est(mac, mask))
    row["eating out ($/person/month)"] = est(eat_pp_usd, mask)[0]
    for item, h in DURABLES.items():
        row[f"% own {item}"] = est(h, mask)[0] * 100
    rows.append(row)
T = pd.DataFrame(rows).set_index("division")
assert abs(T.loc[names, "population (m)"].sum() - pop_div.iloc[:12].sum() / 1e6) < 1e-6
# display order (table and charts alike): % of households in the middle and upper class as shown on the page
# (whole percent), highest first; divisions with the same displayed % are ordered by spending per person
order = T.loc[names].assign(mac_shown=lambda t: t["% households MAC ($6+)"].round(0))
names = order.sort_values(["mac_shown", "consumption per person ($/day)"], ascending=False).index.tolist()
T = T.loc[names + ["Pakistan"]]
T.to_csv(TAB / "top12_divisions_profile.csv", float_format="%.3f")
pd.set_option("display.width", 250, "display.max_columns", 30, "display.float_format", "{:,.2f}".format)
print(f"12 divisions = {SHARE_OF_PK:.1f}% of Pakistan's population")
print(T.drop(columns=["MAC lo", "MAC hi"]).to_string())

# =============================================================================================== page (A4 portrait)
INK, INK2, AXIS, NAVY, PANEL = "#0b0b0b", "#52514e", "#c3c2b7", "#0d366b", "#f3f5f9"
BAR_C = "#2c5f99"
AUTHOR, INSTITUTION, DATE = "Khalid Khurshid Siddiqui", "Al Ghazali University", "1 Dec 2026"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 7.2, "text.color": INK, "text.parse_math": False,
                     "pdf.fonttype": 42, "axes.edgecolor": AXIS})
W_MM, H_MM = 210, 297
fig = plt.figure(figsize=(W_MM / 25.4, H_MM / 25.4))
fx = lambda mm: mm / W_MM
fy = lambda mm: 1 - mm / H_MM
LEFT, RIGHT = 14, 196
label = lambda nm: {"Dera Ghazi Khan": "D.G. Khan"}.get(nm, nm)


def text(x, y, s, **kw):
    kw.setdefault("va", "center")
    return fig.text(fx(x), fy(y), s, **kw)


# ---- header
text(LEFT, 12, "Pakistan's 12 Largest Divisions, 2024-25", fontsize=17, fontweight="bold", color=NAVY)
text(LEFT, 21, f"The 12 most populous divisions ({SHARE_OF_PK:.0f}% of Pakistan's population), cities and villages together, "
     "ranked by the share of\nhouseholds in the middle and upper class: population, spending, eating out and durable goods.",
     fontsize=8, color=INK2, linespacing=1.45)
P = T.loc[names]
pk = T.loc["Pakistan"]
top3 = P["% households MAC ($6+)"].iloc[:3]                    # P is already in table order
mac_lo, mac_hi = top3.min(), top3.max()
pcc_rank = P["consumption per person ($/day)"].sort_values(ascending=False)
phone = P["% own Smartphone & internet"].sort_values()
solar = P["% own Solar panel"].sort_values(ascending=False)
big = ["Karachi", "Lahore", "Rawalpindi"]
msgs = [
    f"{', '.join(top3.index[:2])} and {top3.index[2]} have the largest middle and upper class: "
    f"{mac_lo:.0f}–{mac_hi:.0f}% of households (Pakistan {pk['% households MAC ($6+)']:.0f}%).",
    f"Spending per person ranges from ${pcc_rank.iloc[-1]:.2f} a day in {label(pcc_rank.index[-1])} to "
    f"${pcc_rank.iloc[0]:.2f} in {pcc_rank.index[0]}.",
    f"Smartphone ownership ranges from {phone.iloc[0]:.0f}% of households in {label(phone.index[0])} to "
    f"{phone.iloc[-1]:.0f}% in {phone.index[-1]}.",
    f"Cars, air conditioners and computers are more common in {', '.join(big[:2])} and {big[2]}.",
    f"Solar panels are most common in {solar.index[0]} ({solar.iloc[0]:.0f}%) and {solar.index[1]} ({solar.iloc[1]:.0f}%).",
]
# the last message must hold in the data: each big city at or above the median of the other nine divisions
for it in ["Car", "Air conditioner", "Laptop or computer"]:
    assert P.loc[big, f"% own {it}"].min() >= P.drop(index=big)[f"% own {it}"].median(), it
for i, msg in enumerate(msgs):
    fig.add_artist(plt.Rectangle((fx(LEFT), fy(30.3 + i * 5.0)), fx(1.6), 1.6 / H_MM, facecolor=NAVY, edgecolor="none"))
    text(LEFT + 4, 29.5 + i * 5.0, msg, fontsize=8.6, fontweight="bold")
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(53.5)] * 2, color=NAVY, lw=1.1))

# ---- table
COLS = [("Division (province)", None, LEFT + 1, "left"),
        ("Population", "million", 78, "right"), ("Urban", "million", 98, "right"), ("Rural", "million", 116, "right"),
        ("Spending per\nperson", "$ a day", 141, "right"), ("Middle & upper\nclass (MAC)", "% of households", 169, "right"),
        ("Eating out", "$ per person\na month", 194, "right")]
HY, TY, RH = 63, 71.5, 4.4
for title, unit, x, ha in COLS:
    text(x, HY - 1.6, title, fontsize=7, fontweight="bold", color=INK2, ha=ha, va="bottom", linespacing=1.1)
    if unit:
        text(x, HY + 0.4, unit, fontsize=6.1, color=INK2, ha=ha, va="top", linespacing=1.1)
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(TY - 1.8)] * 2, color=NAVY, lw=0.8))
for i, g in enumerate(names + ["Pakistan"]):
    r = T.loc[g]
    y = TY + i * RH + (1.2 if g == "Pakistan" else 0)
    total = g == "Pakistan"
    if total:
        fig.add_artist(plt.Rectangle((fx(LEFT - 1), fy(y + RH / 2)), fx(RIGHT - LEFT + 2), RH / H_MM,
                                     facecolor="#e3e8f0", edgecolor="none", zorder=-1))
    elif i % 2 == 0:
        fig.add_artist(plt.Rectangle((fx(LEFT - 1), fy(y + RH / 2)), fx(RIGHT - LEFT + 2), RH / H_MM,
                                     facecolor=PANEL, edgecolor="none", zorder=-1))
    w = "bold" if total else "normal"
    vals = [label(g) + (f" ({r.province})" if not total else ""), f"{r['population (m)']:.1f}", f"{r['urban population (m)']:.1f}",
            f"{r['rural population (m)']:.1f}", f"{r['consumption per person ($/day)']:.2f}",
            f"{r['% households MAC ($6+)']:.0f}%", f"{r['eating out ($/person/month)']:.2f}"]
    for (title, unit, x, ha), v in zip(COLS, vals):
        text(x, y, v, ha=ha, fontsize=7.6, fontweight="bold" if (total or title.startswith("Division")) else "normal",
             color=NAVY if total else INK)
TABLE_END = TY + 13 * RH + 1.2
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(TABLE_END - 1.6)] * 2, color=NAVY, lw=0.8))

# ---- durable goods: 3 x 3 small charts, same 12 divisions in the same order
DY = TABLE_END + 4
text(LEFT, DY, "Durable goods: % of households that own each item", fontsize=10.5, fontweight="bold", color=NAVY)
text(LEFT, DY + 4.6, "Same divisions and order as the table. Dashed line: Pakistan.", fontsize=7, color=INK2)
items = list(DURABLES)
NAME_R, PX0, PW, PGAP = 37, 40, 49, 4.5
ROW_TOP = [DY + 9, DY + 9 + 43, DY + 9 + 86]
PANEL_H = 33.5
n = len(names)
for r_, top in enumerate(ROW_TOP):
    bar_top = top + 5.5
    for i, nm in enumerate(names):
        text(NAME_R, bar_top + (i + 0.6) / (n + 1.0) * PANEL_H, label(nm), ha="right", fontsize=6.8, fontweight="bold")
    for k in range(3):
        it = items[r_ * 3 + k]
        x0 = PX0 + k * (PW + PGAP)
        text(x0, top + 1.6, it, fontsize=8, fontweight="bold", color=NAVY)
        vals = P[f"% own {it}"].to_numpy()
        avg = pk[f"% own {it}"]
        ax = fig.add_axes([fx(x0), fy(bar_top + PANEL_H), fx(PW), PANEL_H / H_MM])
        xmax = max(vals.max(), avg) * 1.3
        for i, v in enumerate(vals):
            ax.barh(i, v, 0.7, color=BAR_C, edgecolor="none")
            ax.text(v + xmax * 0.015, i, f"{v:.0f}%", va="center", ha="left", fontsize=6.3, zorder=5,
                    bbox=dict(facecolor="white", edgecolor="none", pad=0.3))
        ax.axvline(avg, color=INK, lw=0.8, ls=(0, (3, 2)), zorder=3)
        ax.text(avg, n - 0.35, f"Pakistan {avg:.0f}%", ha="center", va="top", fontsize=6, zorder=5,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))
        ax.set_xlim(0, xmax); ax.set_ylim(n - 0.5 + 0.9, -0.6)
        ax.set_xticks([]); ax.set_yticks([])
        for s in ("top", "right", "bottom"):
            ax.spines[s].set_visible(False)

# ---- notes
NY = ROW_TOP[-1] + 5.5 + PANEL_H + 2.5
fig.add_artist(plt.Line2D([fx(LEFT), fx(RIGHT)], [fy(NY)] * 2, color=AXIS, lw=0.7))
NOTES = ("Figures cover the whole division, urban and rural; divisions with the same % MAC are ordered by spending per person. "
         "Population is the survey estimate for 2024-25. Spending per person = household consumption ÷ population, including own "
         "produce, gifts and imputed rent. Middle & upper class (MAC): households spending $6 or more per person a day. "
         "Eating out: meals, snacks and drinks bought outside the home. Money in 2023 purchasing-power-parity dollars "
         f"($1 = Rs {RS_PER_USD23:.2f}). Smartphone & internet: a member owns a smartphone; laptop or computer includes desktop. "
         "Source: Pakistan Bureau of Statistics, HIES 2024-25 (30,123 households); author's calculations.")
import textwrap                                                   # wrap to the page width instead of hand-placed breaks
fig.text(fx(LEFT), fy(NY + 1.8), "\n".join(textwrap.wrap(NOTES, 150)),
         fontsize=6.2, color=INK2, va="top", linespacing=1.45)
name = fig.text(fx(LEFT), fy(290), AUTHOR, fontsize=8.5, fontweight="bold", va="top")
fig.canvas.draw()
fig.text(name.get_window_extent().x1 / fig.bbox.width, fy(290), f", {INSTITUTION}", fontsize=8.5, va="top")
fig.text(fx(RIGHT), fy(290), DATE, fontsize=8.5, va="top", ha="right")
fig.savefig(FIG / "top12_divisions_infographic.pdf")
fig.savefig(FIG / "top12_divisions_infographic.png", dpi=200)
print("wrote", FIG / "top12_divisions_infographic.pdf", "| notes start at", round(NY, 1), "mm")
