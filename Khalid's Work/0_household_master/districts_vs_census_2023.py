"""Cross-check HIES 2024-25 geography against the 2023 Census (PBS), district by district and division by division.

Questions answered:
    1. Which districts and divisions exist in Census 2023, and in the HIES coding scheme? Do the lists match?
    2. Which geography does each HIES household carry? (rural: district; urban: division only)
    3. Do HIES weighted households agree with Census households for every district (rural) and division (all)?

Census source: PBS, 7th Population and Housing Census 2023, Table 1 (area, population, urban proportion, household size),
one Excel file per province, downloaded from https://pbs.gov.pk/result-excel/ into census_2023/.
Census households = population / average household size (Table 1 gives household size to one decimal, so census
household counts are approximate, about +/-1-2% for a district).

Unit: the household. HIES households = sum of the household weight.

Run from this folder:  python districts_vs_census_2023.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CENSUS = HERE / "census_2023"
TAB, FIG = HERE / "tables", HERE / "charts"
TAB.mkdir(exist_ok=True); FIG.mkdir(exist_ok=True)
PROVINCE_FILES = {"KHYBER PAKHTUNKHWA": "table_1_kp_province.xlsx", "PUNJAB": "table_1_punjab_province.xlsx",
                  "SINDH": "table_1_sindh_province.xlsx", "BALOCHISTAN": "table_1_balochistan_province.xlsx",
                  "ISLAMABAD CAPITAL TERRITORY": "table_1_islamabad.xlsx"}

# ----------------------------------------------------------------------------------------------- 1. census districts
rows = []
for prov, f in PROVINCE_FILES.items():
    t = pd.read_excel(CENSUS / f, header=None)
    div = None
    first = 4 if prov.startswith("ISLAMABAD") else 5               # row 4 is the province total (Islamabad: the district)
    for _, r in t.iloc[first:].iterrows():
        name = str(r[0]).strip()
        if name in ("nan", "") or name.startswith("*") or pd.isna(r[2]):   # blank rows and footnotes
            continue
        if name.endswith("DIVISION"):
            div = name
            if rows:
                rows[-1]["_open"] = False                      # the division's own RURAL/URBAN rows follow; don't assign them
        elif name in ("RURAL", "URBAN"):
            if rows and rows[-1]["province"] == prov and rows[-1]["_open"]:
                rows[-1][f"{name.lower()}_pop"] = r[2]
                rows[-1][f"{name.lower()}_hhsize"] = r[9]
        elif name.endswith("TEHSIL"):                          # Islamabad repeats itself as a tehsil
            rows and rows[-1].update(_open=False)
        else:                                                  # a district (or Malakand Protected Area)
            if rows:
                rows[-1]["_open"] = False
            rows.append({"province": prov, "census_division": div or "ISLAMABAD", "district": name, "_open": True,
                         "population": r[2], "hhsize": r[9]})
cen = pd.DataFrame(rows).drop(columns="_open")
for a in ("rural", "urban"):
    cen[f"{a}_households"] = (cen[f"{a}_pop"] / cen[f"{a}_hhsize"]).fillna(0)
    cen[f"{a}_pop"] = cen[f"{a}_pop"].fillna(0)
cen["households"] = cen.rural_households + cen.urban_households
assert (abs(cen.rural_pop + cen.urban_pop - cen.population) < 1).all(), "rural + urban must equal each district's total"
# check the parse: district populations add up to the province totals in the same files
for prov, f in PROVINCE_FILES.items():
    total = pd.read_excel(CENSUS / f, header=None).iloc[4, 2]
    assert abs(cen[cen.province == prov].population.sum() - total) < 1, prov

# ----------------------------------------------------------------------------------------------- 2. HIES coding scheme
xl = ROOT / "HIES 2024_2025" / "Coding-Scheme-HIES-2024-25-RUralUrban.xlsx"
sch = pd.read_excel(xl, sheet_name="Rural coding sheet", header=2).dropna(subset=["PR Code"])
sch.columns = ["province", "division", "district", "code", "rural"]
sch_u = pd.read_excel(xl, sheet_name="Urban coding sheet", header=2).dropna(subset=["PR code"])
sch_u.columns = ["province", "division", "code", "urban"]
key = lambda s: s.str.upper().str.replace(" DISTRICT", "").str.replace("[^A-Z]", "", regex=True)
cen["k"], sch["k"] = key(cen.district), key(sch.district)
covered = ~sch.province.isin(["AZAD JAMMU & KASHMIR", "GILGIT-BALTISTAN"])
only_hies = sch[covered & ~sch.k.isin(cen.k)]
only_census = cen[~cen.k.isin(sch.k)]
cen = cen.merge(sch[["k", "code"]], on="k", how="left").drop(columns="k")

# ----------------------------------------------------------------------------------------------- 3. HIES households
m = pd.read_csv(HERE / "outputs" / "household_master.csv", usecols=["prcode", "region", "weight"])
m["code3"] = m.prcode // 100_000
m["division_code"] = m.prcode // 1_000_000
rur = m[m.region == "rural"].groupby("code3").agg(hies_sample_households=("weight", "size"),
                                                  hies_sample_psus=("prcode", "nunique"),
                                                  hies_rural_households=("weight", "sum"))
dist = cen.merge(rur, left_on="code", right_index=True, how="left")
dist["hies / census, rural households"] = dist.hies_rural_households / dist.rural_households
# share of the province's rural households: removes population growth since the census and any calibration of totals
for col, out in [("rural_households", "census share of province rural %"), ("hies_rural_households", "hies share of province rural %")]:
    dist[out] = dist[col] / dist.groupby("province")[col].transform("sum") * 100
dist["note"] = np.select(
    [dist.hies_sample_households.notna(), dist.rural_households < 1],
    ["", "no rural population (fully urban): urban households carry only the division code"],
    "rural population but no HIES sample (not covered in 2024-25)")
dist.to_csv(TAB / "districts_hies_vs_census_2023.csv", index=False, float_format="%.3f")

# divisions: census divisions (plus Islamabad) vs HIES prcode digits 1-2, rural and urban together
div_code = {name.upper(): code // 10 for name, code in zip(sch_u.division, sch_u.code)}
div_code["ISLAMABAD"] = 61
cen["division_code"] = cen.census_division.map(lambda s: div_code.get(s, div_code.get(s.replace(" DIVISION", "") + " DIVISION")))
assert cen.division_code.notna().all(), cen[cen.division_code.isna()].census_division.unique()
hd = m.groupby("division_code").agg(hies_sample_households=("weight", "size"), hies_households=("weight", "sum"))
dv = (cen.groupby(["province", "census_division", "division_code"], as_index=False)
      .agg(census_districts=("district", "size"), census_households=("households", "sum")))
dv = dv.merge(hd, left_on="division_code", right_index=True, how="left")
dv["hies / census, households"] = dv.hies_households / dv.census_households
dv.to_csv(TAB / "divisions_hies_vs_census_2023.csv", index=False, float_format="%.3f")

# ----------------------------------------------------------------------------------------------- print
pd.set_option("display.width", 220, "display.max_rows", 200, "display.float_format", "{:,.3f}".format)
print("Census 2023 units:", len(cen), "districts in", cen.census_division.nunique(), "divisions (Islamabad counted as one)")
print(cen.groupby("province").district.size().to_string())
print("HIES coding scheme:", len(sch), "districts in", sch_u.division.nunique(), "divisions, of which AJK/GB",
      (~covered).sum(), "districts;", covered.sum(), "in the four provinces and Islamabad")
print("In the HIES scheme but not the census:", only_hies.district.tolist(), " in the census but not the scheme:", only_census.district.tolist())
print("\nDistricts with a rural HIES sample:", int(dist.hies_sample_households.notna().sum()))
print(dist[dist.note != ""][["province", "district", "rural_households", "urban_households", "note"]].to_string(index=False))
d_ok = dist[dist.hies_sample_households.notna()]
print("\nRural households, HIES / census, all sampled districts:", round(d_ok.hies_rural_households.sum() / d_ok.rural_households.sum(), 3))
print("District ratio: median", round(d_ok["hies / census, rural households"].median(), 3),
      " middle 80%:", d_ok["hies / census, rural households"].quantile([.1, .9]).round(3).tolist())
print("Sample households per district: median", int(d_ok.hies_sample_households.median()), " min", int(d_ok.hies_sample_households.min()),
      " districts under 100:", int((d_ok.hies_sample_households < 100).sum()))
print("\nDivisions, households HIES / census:")
print(dv.sort_values("hies / census, households")[["province", "census_division", "census_districts", "hies_sample_households",
                                                     "census_households", "hies_households", "hies / census, households"]].to_string(index=False))
print("All divisions:", round(dv.hies_households.sum() / dv.census_households.sum(), 3))

# ----------------------------------------------------------------------------------------------- chart
INK, INK2, GRID, AXIS, NAVY, DOT = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#0d366b", "#1c5cab"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 9, "text.color": INK, "axes.edgecolor": AXIS,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "text.parse_math": False, "savefig.dpi": 200, "savefig.bbox": "tight"})
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12.5, 5.8), gridspec_kw={"wspace": 0.28})
for ax, x, y, n, title, lab in [
        (a1, d_ok.rural_households / 1e3, d_ok.hies_rural_households / 1e3, len(d_ok),
         f"{len(d_ok)} districts: rural households", d_ok.district.str.replace(" DISTRICT", "").str.title()),
        (a2, dv.census_households / 1e3, dv.hies_households / 1e3, len(dv),
         f"{len(dv)} divisions: all households (rural and urban)", dv.census_division.str.replace(" DIVISION", "").str.title())]:
    ax.scatter(x, y, s=26, color=DOT, edgecolor="white", linewidth=0.8, zorder=3)
    hi = max(x.max(), y.max()) * 1.08
    ax.plot([0, hi], [0, hi], color=INK2, lw=0.9, ls=(0, (3, 2)), zorder=2)
    ax.text(hi * 0.62, hi * 0.55, "same as census", ha="left", va="top", fontsize=8, color=INK2)
    ax.set_xlim(0, hi); ax.set_ylim(0, hi)
    ax.set_xlabel("Census 2023 households (thousand)"); ax.set_ylabel("HIES 2024-25 weighted households (thousand)")
    ax.grid(color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold", color=NAVY)
fig.suptitle("HIES 2024-25 households compared with the 2023 Census", x=0.125, y=1.02, ha="left", fontsize=13,
             fontweight="bold", color=NAVY)
fig.text(0.125, -0.04, "Each dot is a district (left, rural households only, because HIES codes districts for rural households only) "
         "or a division (right). Dots on the dashed line agree exactly;\nHIES is 2024-25, so about 4% above the line is expected "
         "from population growth since March 2023. Far below the line: Kurram, Orakzai, Kohlu, Washuk and Surab (one sample PSU\n"
         "of 15-16 households each); far above: Lasbela (x2.3) and Gwadar (x2.6). Census households = "
         "population ÷ average household size, PBS Census 2023 Table 1. HIES households = sum of household weights.",
         fontsize=7.6, color=INK2, linespacing=1.45, va="top")
fig.savefig(FIG / "hies_vs_census_districts_divisions.png"); plt.close(fig)
print("wrote", TAB / "districts_hies_vs_census_2023.csv", "and", FIG / "hies_vs_census_districts_divisions.png")
