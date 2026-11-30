"""Experiment 5: important food and daily items (Section 6F, female questionnaire) by area:
rural vs urban, and smaller towns vs large cities vs Karachi & Lahore (HIES 2024-25).

Section 6F (household expenditure, asked of the female respondent) is stored in sec_6a_consum_exp.dta with the same
item codes: Part A = food, last 14 days; Part B = staples, household goods, personal care, food outside home, last month.

Areas (HIES has no city code: urban PSUs are coded by division only, see Coding-Scheme-HIES-2024-25-RUralUrban.xlsx):
    Rural                    all rural households
    Smaller cities & towns   urban households of the 21 divisions that contain none of Pakistan's 10 largest cities
    Large cities             urban households of the 8 divisions containing Faisalabad, Rawalpindi, Gujranwala, Peshawar,
                             Multan, Hyderabad, Islamabad or Quetta
    Karachi & Lahore         urban households of Karachi and Lahore divisions (almost entirely the two megacities)
Each division's urban part also contains its smaller towns, so the city groups are diluted: true city-town gaps are
if anything larger than shown.

Unit: the household, weighted by the household weight. Per-person quantities are household-weighted means of
(household quantity / household size); a population-based version is computed only to check against PBS Table 3.7.C.
Every estimate has a design-based 95% confidence interval (strata = prcode // 100000, PSU = prcode).

Run from this folder:  python food_items_by_area.py
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# households, areas, classes, the 16 items, recall factors and the design-based estimator
from food_data import AREAS, FIG, GROUPS, ITEMS, RECALL_OF, RS_PER_USD23, TAB, W, d, est, hhsize, qty, rs   # noqa: E402

rows = []
for name, (cs, unit) in ITEMS.items():
    q, r = qty[name].to_numpy(), rs[name].to_numpy()
    consumed = (q > 0) | (r > 0)
    for gname, mask in GROUPS.items():
        row = {"item": name, "recall": RECALL_OF[name], "unit": unit or "", "area": gname, "sample_households": int(mask.sum())}
        row["% households consuming"], row["% lo"], row["% hi"] = (v * 100 for v in est(consumed, mask))
        if unit:
            row[f"quantity per person per month"], row["qty lo"], row["qty hi"] = est(q / hhsize, mask)
            row["quantity per person per month (PBS method)"] = (W[mask] * q[mask]).sum() / (W[mask] * hhsize[mask]).sum()
        row["Rs per household per month"], row["Rs lo"], row["Rs hi"] = est(r, mask)
        row["$ per household per month (2023 PPP)"], row["$ lo"], row["$ hi"] = (v / RS_PER_USD23 for v in est(r, mask))   # 2023 PPP dollars
        row["% of food spending"] = est(r, mask, ratio_den=d.food_pbs)[0] * 100
        rows.append(row)
res = pd.DataFrame(rows)
res.to_csv(TAB / "items_by_area.csv", index=False, float_format="%.3f")

# same comparison among middle-class households only ($6-10 a day), so income is roughly the same in every area
middle = (d.cls == 3).to_numpy()
mrows = []
for name, (cs, unit) in ITEMS.items():
    q, r = qty[name].to_numpy(), rs[name].to_numpy()
    for a in AREAS:
        mask = GROUPS[a] & middle
        row = {"item": name, "unit": unit or "", "area": a, "sample_households": int(mask.sum())}
        row["% households consuming"] = est((q > 0) | (r > 0), mask)[0] * 100
        if unit:
            row["quantity per person per month"], row["qty lo"], row["qty hi"] = est(q / hhsize, mask)
        row["Rs per household per month"] = est(r, mask)[0]
        row["$ per household per month (2023 PPP)"] = row["Rs per household per month"] / RS_PER_USD23
        mrows.append(row)
mid = pd.DataFrame(mrows)
mid.to_csv(TAB / "items_by_area_middle_class_only.csv", index=False, float_format="%.3f")

# ----------------------------------------------------------------------------------------------- check against PBS Table 3.7.C (per capita quantities, urban / rural)
PBS = {"Wheat & flour": (5.76, 7.12), "Rice": (0.89, 0.84), "Pulses": (0.27, 0.25), "Milk, fresh": (6.12, 6.17),
       "Cooking oil": (0.47, 0.17), "Sugar": (1.07, 1.31), "Tea": (79.52, 82.70), "Eggs": (3.44, 2.44)}
chk = []
for name, (u, r_) in PBS.items():
    for gname, ref in [("Urban (all)", u), ("Rural", r_)]:
        ours = res[(res.item == name) & (res.area == gname)]["quantity per person per month (PBS method)"].item()
        chk.append({"item": name, "area": gname, "PBS Table 3.7.C": ref, "ours (PBS method)": round(ours, 2),
                    "difference %": round((ours / ref - 1) * 100, 1)})
chk = pd.DataFrame(chk)
chk.to_csv(TAB / "check_vs_pbs_table_3_7_C.csv", index=False)

# ----------------------------------------------------------------------------------------------- print
pd.set_option("display.width", 250, "display.max_columns", 30, "display.float_format", "{:,.2f}".format)
print("Sample households:", {g: int(m.sum()) for g, m in GROUPS.items()})
print("Household-weighted share of urban households:", {a: round(W[GROUPS[a]].sum() / W[GROUPS['Urban (all)']].sum() * 100, 1)
                                                        for a in AREAS[1:]})
for col in ["quantity per person per month", "% households consuming", "$ per household per month (2023 PPP)", "% of food spending"]:
    print("\n", col.upper())
    print(res.pivot(index="item", columns="area", values=col).reindex(index=list(ITEMS), columns=AREAS + ["Urban (all)", "Pakistan"]))
print("\nCHECK VS PBS TABLE 3.7.C\n", chk.to_string(index=False))
print("\nMIDDLE CLASS ONLY: sample", mid.groupby("area").sample_households.first().reindex(AREAS).to_dict())
for col in ["quantity per person per month", "% households consuming", "$ per household per month (2023 PPP)"]:
    print("\n", col.upper(), "(middle class only)")
    print(mid.pivot(index="item", columns="area", values=col).reindex(index=list(ITEMS), columns=AREAS))

# =============================================================================================== charts
INK, INK2, GRID, AXIS, NAVY = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b"
AREA_COLORS = ["#72bcab", "#3f9e8b", "#1d7766", "#0b4f43"]      # rural -> megacity, one hue light to dark (validated ordinal)
SHORT = ["Rural", "Smaller\ntowns", "Large\ncities", "Karachi &\nLahore"]
plt.rcParams.update({
    "font.family": "Segoe UI", "font.size": 9, "text.color": INK, "axes.labelcolor": INK2, "axes.edgecolor": AXIS,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "text.parse_math": False,
    "savefig.dpi": 200, "savefig.bbox": "tight", "figure.facecolor": "white",
})
QTY, PCT, USD = "quantity per person per month", "% households consuming", "$ per household per month (2023 PPP)"
PANELS = [("Wheat & flour", QTY, "kg per person per month", "{:.1f}"),
          ("Sugar", QTY, "kg per person per month", "{:.2f}"),
          ("Milk, fresh", QTY, "litres per person per month", "{:.1f}"),
          ("Eating out & takeaway", USD, "$ per household per month (2023 PPP)", "${:.1f}"),
          ("Vegetable ghee", PCT, "% of households using it", "{:.0f}%"),
          ("Cooking oil", PCT, "% of households using it", "{:.0f}%"),
          ("Meat (beef, mutton, chicken)", QTY, "kg per person per month", "{:.2f}"),
          ("Eggs", QTY, "eggs per person per month", "{:.1f}")]


def values(table, item, col):
    t = table[table.item == item].set_index("area")[col]
    return t.reindex(AREAS).to_numpy(float)


def draw(table, title, note, fname):
    fig, axes = plt.subplots(2, 4, figsize=(12.5, 6.9), gridspec_kw={"hspace": 0.75, "wspace": 0.28})
    for ax, (item, col, unit, fmt) in zip(axes.flat, PANELS):
        v = values(table, item, col)
        top = max(values(res, item, col).max(), values(mid, item, col).max()) * 1.18    # same scale on both charts
        ax.bar(range(4), v, 0.68, color=AREA_COLORS, edgecolor="white", linewidth=1)
        for i, x in enumerate(v):
            ax.text(i, x + top * 0.02, fmt.format(x), ha="center", va="bottom", fontsize=8.6, fontweight="bold")
        ax.set_ylim(0, top); ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_xticks(range(4), SHORT, fontsize=7.6)
        ax.set_title(item.replace(" (beef, mutton, chicken)", ""), loc="left", fontsize=10.2, fontweight="bold", color=NAVY, pad=16)
        ax.text(0, 1.035, unit, transform=ax.transAxes, fontsize=7.8, color=INK2)
    fig.suptitle(title, x=0.125, y=1.0, ha="left", fontsize=13, fontweight="bold", color=NAVY)
    fig.text(0.125, 0.955, note, fontsize=8.6, color=INK2)
    fig.text(0.125, 0.0, "Areas: urban households grouped by division (HIES has no city code). Large cities = urban parts of the divisions of "
             "Faisalabad, Rawalpindi, Gujranwala, Peshawar, Multan,\nHyderabad, Islamabad and Quetta; Karachi & Lahore = urban parts of "
             "those divisions; smaller towns = urban parts of the other 21 divisions. Meat: beef, mutton, chicken; quantities "
             "include own produce and gifts.\nSource: HIES 2024-25 (PBS), Section 6F; household-weighted. Sugar: desi and milled "
             "(without gur), as in PBS Table 3.7.C.", fontsize=7.4, color=INK2, linespacing=1.45, va="top")
    fig.savefig(FIG / fname); plt.close(fig)


n_all = {a: int(GROUPS[a].sum()) for a in AREAS}
n_mid = {a: int((GROUPS[a] & middle).sum()) for a in AREAS}
draw(res, "Food habits: villages, small towns and big cities",
     "All households.  Sample: " + ", ".join(f"{a} {n:,}" for a, n in n_all.items()), "food_by_area_all.png")
draw(mid, "Food habits at the same income: middle-class households only ($6-10 per person a day)",
     "Middle-class households only, so income is about the same in every area.  Sample: "
     + ", ".join(f"{a} {n:,}" for a, n in n_mid.items()), "food_by_area_middle_class.png")
print("charts written to", FIG)
