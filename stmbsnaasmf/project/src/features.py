"""Build household and person analysis tables from cleaned HIES parquets."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import (
    CLEAN,
    FIES_ITEMS,
    FLUSH_TOILET,
    FOOD_GROUPS,
    IMPROVED_WATER,
    PART_A_FOOD,
    PROVINCE,
    REGION,
    SOLID_FUEL,
)


def _read(name: str, columns: list[str] | None = None) -> pd.DataFrame:
    return pd.read_parquet(CLEAN / name, columns=columns)


def weighted_mean(values: pd.Series, weights: pd.Series) -> float:
    mask = values.notna() & weights.notna()
    if mask.sum() == 0:
        return float("nan")
    return float(np.average(values[mask].astype(float), weights=weights[mask].astype(float)))


def weighted_share(flag: pd.Series, weights: pd.Series) -> float:
    return weighted_mean(flag.astype(float), weights)


def weighted_rate_ci(flag: pd.Series, weights: pd.Series) -> dict:
    """Weighted share with a Kish effective-sample 95% interval.

    This is a simple design approximation, not a full survey variance estimator.
    """
    mask = flag.notna() & weights.notna()
    values = flag[mask].astype(float)
    w = weights[mask].astype(float)
    rate = weighted_share(values, w)
    if len(w) == 0:
        return {"rate": float("nan"), "n": 0, "neff": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")}
    neff = float((float(w.sum()) ** 2) / float(np.square(w).sum()))
    se = float(np.sqrt(max(rate, 0.0) * max(1.0 - rate, 0.0) / neff)) if neff > 0 else float("nan")
    return {
        "rate": rate,
        "n": int(mask.sum()),
        "neff": neff,
        "ci_low": max(0.0, rate - 1.96 * se),
        "ci_high": min(1.0, rate + 1.96 * se),
    }


def province_label(df: pd.DataFrame) -> pd.Series:
    label = df["province"].map(PROVINCE).fillna("Other")
    if "is_islamabad" in df.columns:
        label = label.mask(df["is_islamabad"].fillna(False).astype(bool), "Islamabad")
    return label


def _valid_member_id(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    return values.notna() & (values > 0) & (values < 98)


def kinship_features(roster: pd.DataFrame) -> pd.DataFrame:
    """Household kinship-graph features from spouse, father, and mother IDs."""
    persons = roster[["hhcode", "idc"]].dropna().copy()
    persons["idc"] = persons["idc"].astype("int64")
    member_keys = set(zip(persons["hhcode"].astype("int64"), persons["idc"]))

    edge_rows: list[tuple[int, int, int]] = []
    for rel_col in ("s1aq07", "s1aq08", "s1aq09"):
        links = roster.loc[_valid_member_id(roster[rel_col]), ["hhcode", "idc", rel_col]].copy()
        links["idc"] = links["idc"].astype("int64")
        links["other"] = pd.to_numeric(links[rel_col], errors="coerce").astype("int64")
        for hh, a, b in zip(links["hhcode"].astype("int64"), links["idc"], links["other"]):
            if a == b:
                continue
            if (hh, a) in member_keys and (hh, b) in member_keys:
                lo, hi = (a, b) if a < b else (b, a)
                edge_rows.append((int(hh), int(lo), int(hi)))

    edges = pd.DataFrame(edge_rows, columns=["hhcode", "a", "b"]).drop_duplicates()
    n_edges = edges.groupby("hhcode").size().rename("kin_edges")

    degree_parts = []
    if len(edges):
        left = edges.rename(columns={"a": "idc"})[["hhcode", "idc"]]
        right = edges.rename(columns={"b": "idc"})[["hhcode", "idc"]]
        degree_parts = [left, right]
    if degree_parts:
        linked = pd.concat(degree_parts, ignore_index=True).drop_duplicates()
        linked["linked"] = 1
    else:
        linked = pd.DataFrame(columns=["hhcode", "idc", "linked"])

    members = persons.merge(linked, on=["hhcode", "idc"], how="left")
    members["linked"] = members["linked"].fillna(0)
    isolates = members.groupby("hhcode")["linked"].apply(lambda s: float((s == 0).mean())).rename("kin_isolate_share")

    size = persons.groupby("hhcode").size().rename("hh_size_check")
    out = pd.concat([size, n_edges, isolates], axis=1).reset_index()
    out["kin_edges"] = out["kin_edges"].fillna(0).astype(int)
    out["kin_isolate_share"] = out["kin_isolate_share"].fillna(1.0)
    denom = out["hh_size_check"] * (out["hh_size_check"] - 1) / 2
    out["kin_density"] = np.where(denom > 0, out["kin_edges"] / denom, 0.0)
    return out.drop(columns=["hh_size_check"])


def food_features() -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Aggregate Part A food items. Returns household features, item matrix inputs, and row count."""
    cons = _read("sec_6a_consum_exp.parquet", columns=["hhcode", "itc", "v1", "q1"])
    n_rows = len(cons)
    food = cons[cons["itc"].between(*PART_A_FOOD)].copy()
    food["consumed"] = food["v1"].fillna(0).gt(0) | food["q1"].fillna(0).gt(0)
    food = food[food["consumed"]]

    hh = food.groupby("hhcode").agg(
        food_item_count=("itc", "nunique"),
        food_fortnight_rs=("v1", "sum"),
    )
    for name, (lo, hi) in FOOD_GROUPS.items():
        grp = food[food["itc"].between(lo, hi)]
        hh[f"food_{name}"] = grp.groupby("hhcode")["itc"].nunique()
    hh = hh.fillna(0).reset_index()
    protein_cols = ["food_meat", "food_fish", "food_dairy_eggs"]
    hh["food_protein_items"] = hh[protein_cols].sum(axis=1)
    hh["food_diversity"] = hh["food_item_count"]
    return hh, food[["hhcode", "itc"]], n_rows


def build_person_table() -> pd.DataFrame:
    roster = _read(
        "plist_roster.parquet",
        columns=[
            "hhcode",
            "idc",
            "prcode",
            "province",
            "region",
            "s1aq02",
            "s1aq03",
            "s1aq51",
            "s1aq06",
            "weight",
            "is_islamabad",
        ],
    )
    ict = _read(
        "sec_02c_ict.parquet",
        columns=[
            "hhcode",
            "idc",
            "s2cq01",
            "s2cq02",
            "s2cq03",
            "s2cq05",
            "s2cq08",
            "s2cq092",
            "s2cq093",
            "s2cq099",
            "s2cq15",
            "s2cq141",
            "s2cq142",
            "s2cq143",
            "s2cq145",
            "s2cq146",
            "s2cq147",
            "s2cq148",
        ],
    )
    edu = _read(
        "sec_2ab_education.parquet",
        columns=["hhcode", "idc", "s2aq01", "s2aq02", "s2bq01", "s2bq05"],
    )
    emp = _read(
        "sec_1b_emp_income.parquet",
        columns=["hhcode", "idc", "s1bq01", "s1bq02", "s1bq14"],
    )

    person = roster.merge(ict, on=["hhcode", "idc"], how="left")
    person = person.merge(edu, on=["hhcode", "idc"], how="left")
    person = person.merge(emp, on=["hhcode", "idc"], how="left")

    person["age"] = pd.to_numeric(person["s1aq51"], errors="coerce")
    person["female"] = person["s1aq03"].eq(2)
    person["male"] = person["s1aq03"].eq(1)
    person["province_name"] = province_label(person)
    person["region_name"] = person["region"].map(REGION)
    person["uses_internet"] = person["s2cq05"].eq(1)
    person["no_internet"] = person["s2cq05"].eq(2)
    person["used_phone"] = person["s2cq01"].isin([1, 2, 3])
    person["has_phone"] = person["used_phone"]
    person["owns_phone"] = person["s2cq02"].isin([1, 2, 3])
    person["owns_smartphone"] = person["s2cq02"].isin([2, 3])
    person["has_account"] = person["s2cq15"].isin([1, 2, 3])
    person["has_bank_account"] = person["s2cq15"].isin([1, 3])
    person["has_mobile_money"] = person["s2cq15"].isin([2, 3])
    person["no_account"] = person["s2cq15"].eq(4)
    person["sought_health_info"] = person["s2cq092"].eq(2)
    person["sought_gov_info"] = person["s2cq093"].eq(3)
    person["used_social_network"] = person["s2cq099"].eq(9)
    person["can_read"] = person["s2aq01"].eq(1)
    person["working"] = person["s1bq01"].eq(1)
    person["digital_work"] = person["s1bq14"].isin([1, 2, 3])
    person["ict_eligible_compare"] = person["age"].ge(15) & person["s2cq05"].notna()
    return person


def build_household_table(person: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    roster = _read("plist_roster.parquet")
    fies = _read("sec_05m4_fies.parquet")
    housing = _read("sec_05m1_housingchar.parquet")
    wash = _read("sec_05m2_watersanitation.parquet")
    decision = _read("Sec_04e_decisionmaking.parquet")
    diarrhoea = _read("Sec_03a_diarrhoea.parquet", columns=["hhcode", "s3aq01", "s3aq05", "s3aq12"])
    malaria = _read("sec_03c_malaria.parquet", columns=["hhcode", "s3cq01", "s3cq13"])
    weights = _read("weight.parquet", columns=["prcode", "weight"])

    food_hh, food_items, n_cons_rows = food_features()
    kin = kinship_features(roster)

    demo = roster.groupby("hhcode").agg(
        prcode=("prcode", "first"),
        province=("province", "first"),
        region=("region", "first"),
        is_islamabad=("is_islamabad", "first"),
        hh_size=("idc", "size"),
        n_female=("s1aq03", lambda s: int((s == 2).sum())),
        n_male=("s1aq03", lambda s: int((s == 1).sum())),
        mean_age=("s1aq51", "mean"),
        n_children=("s1aq51", lambda s: int((s < 15).sum())),
        n_elderly=("s1aq51", lambda s: int((s >= 65).sum())),
        n_working_age=("s1aq51", lambda s: int(((s >= 15) & (s < 65)).sum())),
        female_head=("s1aq02", lambda s: int(((roster.loc[s.index, "s1aq02"] == 1) & (roster.loc[s.index, "s1aq03"] == 2)).any())),
        has_grandchild=("s1aq02", lambda s: int((s == 4).any())),
        has_grandparent=("s1aq02", lambda s: int((s == 11).any())),
    ).reset_index()
    demo["dependency_ratio"] = (demo["n_children"] + demo["n_elderly"]) / demo["n_working_age"].clip(lower=1)
    demo["three_generation"] = ((demo["has_grandchild"] == 1) | (demo["has_grandparent"] == 1)).astype(int)
    demo["province_name"] = province_label(demo)
    demo["region_name"] = demo["region"].map(REGION)

    adults = person[person["age"].ge(15)].copy()
    ict_hh = adults.groupby("hhcode").agg(
        n_adults_ict=("idc", "size"),
        share_internet=("uses_internet", "mean"),
        any_internet=("uses_internet", "max"),
        n_internet_users=("uses_internet", "sum"),
        share_phone=("has_phone", "mean"),
        share_smartphone=("owns_smartphone", "mean"),
        share_account=("has_account", "mean"),
        any_account=("has_account", "max"),
        share_health_info=("sought_health_info", "mean"),
        any_health_info=("sought_health_info", "max"),
        share_literate=("can_read", "mean"),
        share_working=("working", "mean"),
        any_digital_work=("digital_work", "max"),
    ).reset_index()

    women = adults[adults["female"]]
    men = adults[adults["male"]]
    women_ict = women.groupby("hhcode").agg(
        women_internet=("uses_internet", "mean"),
        women_account=("has_account", "mean"),
        women_health_info=("sought_health_info", "mean"),
        women_phone=("has_phone", "mean"),
    )
    men_ict = men.groupby("hhcode").agg(
        men_internet=("uses_internet", "mean"),
        men_account=("has_account", "mean"),
        men_health_info=("sought_health_info", "mean"),
    )
    gender = women_ict.join(men_ict, how="outer").reset_index()
    gender["internet_gender_gap"] = gender["men_internet"] - gender["women_internet"]
    gender["account_gender_gap"] = gender["men_account"] - gender["women_account"]

    fies = fies.copy()
    complete = fies[FIES_ITEMS].notna().all(axis=1)
    fies["fies_complete"] = complete
    fies["fies_score"] = fies[FIES_ITEMS].eq(1).sum(axis=1).where(complete)
    fies["fies_moderate"] = fies["fies_score"].ge(4)
    fies["fies_severe"] = fies["fies_score"].ge(7)
    fies_keep = fies[["hhcode", "fies_complete", "fies_score", "fies_moderate", "fies_severe"]].copy()

    house = housing[
        [
            "hhcode",
            "s5m1q01",
            "s5m1q02",
            "s5m1q03",
            "s5m1q04",
            "s5m1q08",
            "s5m1q10",
            "s5m1q111a",
            "s5m1q113a",
            "s5m1q115a",
            "s5m1q119a",
        ]
    ].copy()
    house["rooms"] = pd.to_numeric(house["s5m1q04"], errors="coerce")
    house["hh_internet_facility"] = house["s5m1q111a"].eq(1)
    house["hh_smartphone"] = house["s5m1q113a"].eq(1)
    house["hh_computer"] = house["s5m1q115a"].eq(1)
    house["hh_tv"] = house["s5m1q119a"].eq(1)
    house["solid_cooking_fuel"] = house["s5m1q08"].isin(SOLID_FUEL)
    house["electric_lighting"] = house["s5m1q10"].eq(1)
    house["female_owner"] = house["s5m1q02"].eq(2)

    water = wash[["hhcode", "s5m2q01", "s5m2q04", "s5m2q10", "s5m2q15", "s5m2q18"]].copy()
    water["improved_water"] = water["s5m2q01"].isin(IMPROVED_WATER)
    water["treats_water"] = water["s5m2q04"].eq(1)
    water["flush_toilet"] = water["s5m2q10"].isin(FLUSH_TOILET)
    water["no_toilet"] = water["s5m2q10"].eq(1)
    water["piped_sewer"] = water["s5m2q15"].eq(1)
    water["uses_soap"] = water["s5m2q18"].eq(1)

    dec = decision.copy()
    food_decision = dec["s4eq071"]
    dec["woman_food_voice"] = food_decision.isin([1, 3, 4, 5])
    dec["head_alone_food"] = food_decision.eq(2)
    dec_hh = dec.groupby("hhcode").agg(
        n_women_decision=("idc", "size"),
        woman_food_voice=("woman_food_voice", "mean"),
        head_alone_food=("head_alone_food", "mean"),
    ).reset_index()

    dia = diarrhoea.groupby("hhcode").agg(
        child_diarrhoea=("s3aq01", lambda s: int((s == 1).any())),
        diarrhoea_consulted=("s3aq05", lambda s: int((s == 1).any())),
        diarrhoea_ors=("s3aq12", lambda s: int((s == 1).any())),
        n_under5_module=("s3aq01", "size"),
    ).reset_index()

    mal = malaria.groupby("hhcode").agg(
        malaria_or_dengue=("s3cq01", lambda s: int(s.isin([1, 2, 3]).any())),
        tb_curable_known_share=("s3cq13", lambda s: float((s == 1).mean()) if s.notna().any() else np.nan),
    ).reset_index()

    hh = demo.merge(weights, on="prcode", how="left")
    for frame in (fies_keep, ict_hh, gender, house, water, food_hh, kin, dec_hh, dia, mal):
        hh = hh.merge(frame, on="hhcode", how="left")

    hh["any_internet"] = hh["any_internet"].fillna(False).astype(bool)
    hh["any_account"] = hh["any_account"].fillna(False).astype(bool)
    hh["any_health_info"] = hh["any_health_info"].fillna(False).astype(bool)
    hh["rooms_per_person"] = hh["rooms"] / hh["hh_size"].clip(lower=1)
    hh["information_broker"] = (
        hh["n_internet_users"].fillna(0).eq(1) & hh["n_adults_ict"].fillna(0).ge(2)
    )
    hh[" digitally_disconnected"] = ~hh["any_internet"]
    hh = hh.rename(columns={" digitally_disconnected": "digitally_disconnected"})
    hh["joint_risk"] = hh["fies_moderate"].fillna(False) & hh["digitally_disconnected"]

    meta = {
        "n_households": int(hh["hhcode"].nunique()),
        "n_persons": int(len(roster)),
        "n_consumption_rows": int(n_cons_rows),
        "n_food_item_rows": int(len(food_items)),
        "n_fies_complete": int(hh["fies_complete"].fillna(False).sum()),
        "weight_missing": int(hh["weight"].isna().sum()),
    }
    return hh, food_items, meta
