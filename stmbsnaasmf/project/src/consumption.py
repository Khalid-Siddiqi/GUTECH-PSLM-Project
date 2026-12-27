"""Annualise HIES 2024-25 consumption and attach durable ownership.

Recall periods follow the HIES 2024-25 male and female questionnaires:
Part A food is fortnightly, Parts B and C are monthly, Parts D and E are yearly.
House rent is yearly in this round. Item value is the sum of paid, in-kind,
own-produced, and gift columns.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import CLEAN

VALUE_COLS = ["v1", "v2", "v3", "v4"]

# Part A, last 14 days.
FORTNIGHT_CODES = (
    set(range(11201, 11411))
    | set(range(11601, 11811))
    | set(range(11901, 11909))
    | set(range(12201, 12207))
)

# Parts B and C, last month. Rent is not in this set: the 2024-25 form records it yearly.
MONTHLY_CODES = (
    set(range(11101, 11121))
    | set(range(11501, 11507))
    | set(range(11909, 11913))
    | set(range(12101, 12104))
    | set(range(22001, 22009))
    | {44101, 44201}
    | set(range(45101, 45407))
    | set(range(56101, 56114))
    | set(range(110001, 110022))
    | set(range(121101, 121310))
)

FOOD_CODES = (
    set(range(11101, 12207))
    | set(range(110001, 110022))
)
ESSENTIAL_FOOD_CODES = (
    set(range(11101, 11116))
    | set(range(11501, 11507))
    | set(range(11701, 11714))
    | {11801, 11802}
)
MILK_CODES = set(range(11401, 11411))
MEAT_CODES = set(range(11201, 11303))
FRUIT_CODES = set(range(11601, 11614))
FUEL_CODES = set(range(45101, 45407))
TRANSPORT_CODES = set(range(71101, 73503))
EDUCATION_CODES = set(range(101001, 101007)) | set(range(95101, 95105))
HEALTH_CODES = set(range(61101, 62105))
RENT_CODES = {41101, 42101, 42102, 42103}

DURABLE_CODES = {
    "fan": [710],
    "tv": [702, 703],
    "washing_machine": [706],
    "refrigerator": [704],
    "sewing_machine": [714],
    "motorcycle": [728, 729],
    "air_conditioner": [708],
    "car": [730],
}


def recall_multiplier(code: int) -> int:
    if code in FORTNIGHT_CODES:
        return 26
    if code in MONTHLY_CODES:
        return 12
    return 1


def _item_values() -> pd.DataFrame:
    cons = pd.read_parquet(
        CLEAN / "sec_6a_consum_exp.parquet",
        columns=["hhcode", "itc", *VALUE_COLS],
    )
    cons["itc"] = cons["itc"].astype(int)
    cons["value"] = cons[VALUE_COLS].fillna(0).sum(axis=1)
    cons["multiplier"] = cons["itc"].map(recall_multiplier)
    cons["annual"] = cons["value"] * cons["multiplier"]
    return cons


def _sum_codes(cons: pd.DataFrame, codes: set[int], name: str) -> pd.Series:
    part = cons[cons["itc"].isin(codes)]
    return part.groupby("hhcode")["annual"].sum().rename(name)


def build_consumption_table() -> pd.DataFrame:
    cons = _item_values()
    hh = cons.groupby("hhcode")["annual"].sum().rename("annual_consumption").to_frame()
    pieces = [
        _sum_codes(cons, FOOD_CODES, "annual_food"),
        _sum_codes(cons, ESSENTIAL_FOOD_CODES, "annual_essential_food"),
        _sum_codes(cons, MILK_CODES, "annual_milk"),
        _sum_codes(cons, MEAT_CODES, "annual_meat"),
        _sum_codes(cons, FRUIT_CODES, "annual_fruit"),
        _sum_codes(cons, FUEL_CODES, "annual_fuel"),
        _sum_codes(cons, TRANSPORT_CODES, "annual_transport"),
        _sum_codes(cons, EDUCATION_CODES, "annual_education"),
        _sum_codes(cons, HEALTH_CODES, "annual_health"),
        _sum_codes(cons, RENT_CODES, "annual_rent"),
    ]
    for piece in pieces:
        hh = hh.join(piece, how="left")
    hh = hh.fillna(0).reset_index()
    total = hh["annual_consumption"].replace(0, np.nan)
    for col in [
        "annual_food",
        "annual_essential_food",
        "annual_milk",
        "annual_meat",
        "annual_fruit",
        "annual_fuel",
        "annual_transport",
        "annual_education",
        "annual_health",
        "annual_rent",
    ]:
        hh[col.replace("annual_", "share_")] = hh[col] / total
    hh["monthly_consumption"] = hh["annual_consumption"] / 12
    return hh


def build_durable_table() -> pd.DataFrame:
    items = pd.read_parquet(CLEAN / "sec_7.parquet", columns=["hhcode", "itc", "s7m_b"])
    covered = pd.read_parquet(
        CLEAN / "sec_7__item_totals_excluded.parquet",
        columns=["hhcode"],
    )
    items["itc"] = items["itc"].astype(int)
    items["owned_now"] = items["s7m_b"].fillna(0).gt(0)

    out = pd.DataFrame({"hhcode": covered["hhcode"].drop_duplicates()})
    out["durable_module"] = True
    for name, codes in DURABLE_CODES.items():
        owned = (
            items[items["itc"].isin(codes) & items["owned_now"]]
            .groupby("hhcode")
            .size()
            .gt(0)
            .rename(name)
        )
        out = out.merge(owned, on="hhcode", how="left")
        out[name] = out[name].eq(True)

    housing = pd.read_parquet(
        CLEAN / "sec_05m1_housingchar.parquet",
        columns=["hhcode", "s5m1q113a", "s5m1q115a", "s5m1q116a", "s5m1q01", "s5m1q08"],
    )
    housing["smartphone"] = housing["s5m1q113a"].eq(1)
    housing["computer"] = housing["s5m1q115a"].eq(1) | housing["s5m1q116a"].eq(1)
    housing["owner_occupied"] = housing["s5m1q01"].isin([1, 2])
    housing["gas_cooking"] = housing["s5m1q08"].eq(2)
    out = housing.merge(out, on="hhcode", how="left")
    out["durable_module"] = out["durable_module"].eq(True)
    return out


def assign_population_quintiles(hh: pd.DataFrame) -> pd.DataFrame:
    """Assign quintiles so each group holds about 20% of the weighted population."""
    out = hh.sort_values(["pc_monthly", "hhcode"]).copy()
    pop_weight = out["weight"] * out["hh_size"]
    cumulative = pop_weight.cumsum() / pop_weight.sum()
    out["quintile"] = np.searchsorted([0.2, 0.4, 0.6, 0.8], cumulative, side="left") + 1
    out["quintile"] = out["quintile"].clip(upper=5).astype(int)
    out["quintile_label"] = out["quintile"].map(
        {1: "Q1 poorest", 2: "Q2", 3: "Q3", 4: "Q4", 5: "Q5 richest"}
    )
    return out.sort_index()
