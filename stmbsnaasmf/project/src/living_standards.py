"""Consumption ranks, durable ladder, Engel shares, and the digital join."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from .config import CLEAN, FIG, TAB
from .consumption import assign_population_quintiles, build_consumption_table, build_durable_table
from .features import weighted_mean, weighted_share

PALETTE = ["#1f4e79", "#c47b2b", "#2f6f4e", "#8c3a4a", "#4c4c4c"]
QUINTILE_ORDER = ["Q1 poorest", "Q2", "Q3", "Q4", "Q5 richest"]
PAID_WORK = {1, 2, 3, 4, 5, 7, 8, 9, 10}
LADDER = [
    ("Fan", "fan"),
    ("TV", "tv"),
    ("Smartphone", "smartphone"),
    ("Washing machine", "washing_machine"),
    ("Refrigerator", "refrigerator"),
    ("Sewing machine", "sewing_machine"),
    ("Motorcycle", "motorcycle"),
    ("Computer or laptop", "computer"),
    ("Air conditioner", "air_conditioner"),
    ("Car", "car"),
]
ENGEL = [
    ("Food", "share_food"),
    ("Essential food", "share_essential_food"),
    ("Milk", "share_milk"),
    ("Meat and fish", "share_meat"),
    ("Fruit", "share_fruit"),
    ("Fuel", "share_fuel"),
    ("Transport", "share_transport"),
    ("Education", "share_education"),
    ("Health", "share_health"),
]


def _save(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=160, bbox_inches="tight")
    plt.close(fig)


def attach_living_standards(hh: pd.DataFrame) -> pd.DataFrame:
    cons = build_consumption_table()
    durables = build_durable_table()
    out = hh.merge(cons, on="hhcode", how="left")
    out = out.merge(durables, on="hhcode", how="left")
    out = out.copy()
    out["annual_consumption"] = out["annual_consumption"].fillna(0)
    out["monthly_consumption"] = out["monthly_consumption"].fillna(0)
    out["pc_monthly"] = out["monthly_consumption"] / out["hh_size"].clip(lower=1)
    ranked = assign_population_quintiles(out)
    return ranked


def _quintile_bounds(hh: pd.DataFrame) -> list[dict]:
    rows = []
    for q in range(1, 6):
        part = hh[hh["quintile"].eq(q)]
        rows.append(
            {
                "quintile": q,
                "label": part["quintile_label"].iloc[0],
                "n_households": int(len(part)),
                "pc_monthly_min": float(part["pc_monthly"].min()),
                "pc_monthly_max": float(part["pc_monthly"].max()),
                "weighted_pc_monthly": weighted_mean(part["pc_monthly"], part["weight"] * part["hh_size"]),
                "weighted_hh_monthly": weighted_mean(part["monthly_consumption"], part["weight"]),
            }
        )
    return rows


def _hh_rate(part: pd.DataFrame, col: str) -> float:
    valid = part[part[col].notna()]
    if valid.empty:
        return float("nan")
    return weighted_share(valid[col].astype(float), valid["weight"])


def analyse_living_standards(hh: pd.DataFrame, person: pd.DataFrame) -> dict:
    sns.set_theme(style="whitegrid", context="talk")
    fies = hh[hh["fies_complete"].fillna(False)].copy()
    adults = person[person["ict_eligible_compare"]].merge(
        hh[["hhcode", "quintile", "quintile_label"]],
        on="hhcode",
        how="left",
    )

    bounds = pd.DataFrame(_quintile_bounds(hh))
    bounds.to_csv(TAB / "consumption_quintile_bounds.csv", index=False)

    durable_rows = []
    covered = hh[hh["durable_module"].fillna(False)]
    for label, col in LADDER:
        source = hh if col in {"smartphone", "computer"} else covered
        for quintile_label, part in source.groupby("quintile_label"):
            durable_rows.append(
                {
                    "quintile": quintile_label,
                    "item": label,
                    "rate": _hh_rate(part, col),
                    "n": int(part[col].notna().sum()),
                }
            )
        durable_rows.append(
            {
                "quintile": "All",
                "item": label,
                "rate": _hh_rate(source, col),
                "n": int(source[col].notna().sum()),
            }
        )
    durables = pd.DataFrame(durable_rows)
    durables.to_csv(TAB / "durable_ladder_by_quintile.csv", index=False)

    fig, ax = plt.subplots(figsize=(11, 6))
    plot = durables[durables["quintile"].ne("All")]
    sns.lineplot(
        data=plot,
        x="quintile",
        y="rate",
        hue="item",
        marker="o",
        ax=ax,
    )
    ax.set_xlabel("")
    ax.set_ylabel("Households owning the item")
    ax.set_title("The durable ladder in 2024-25, with the smartphone added")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(title="", bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=9)
    _save(fig, "14_durable_ladder.png")

    engel_rows = []
    for label, col in ENGEL:
        for quintile_label, part in hh.groupby("quintile_label"):
            engel_rows.append(
                {
                    "quintile": quintile_label,
                    "category": label,
                    "share": weighted_mean(part[col], part["weight"]),
                }
            )
    engel = pd.DataFrame(engel_rows)
    engel.to_csv(TAB / "engel_shares_by_quintile.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharex=True)
    left = engel[engel["category"].isin(["Food", "Essential food", "Milk", "Meat and fish", "Fruit"])]
    right = engel[engel["category"].isin(["Fuel", "Transport", "Education", "Health"])]
    sns.lineplot(data=left, x="quintile", y="share", hue="category", marker="o", ax=axes[0])
    sns.lineplot(data=right, x="quintile", y="share", hue="category", marker="o", ax=axes[1])
    for ax, title in zip(axes, ["Food shares fall as consumption rises", "Non-food shares"]):
        ax.set_title(title)
        ax.set_xlabel("")
        ax.set_ylabel("Share of annual consumption")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
        ax.legend(title="", fontsize=8)
    _save(fig, "15_engel_shares.png")

    story_rows = []
    for quintile_label in QUINTILE_ORDER:
        homes = fies[fies["quintile_label"].eq(quintile_label)]
        people = adults[adults["quintile_label"].eq(quintile_label)]
        row = {
            "quintile": quintile_label,
            "fies_moderate": weighted_share(homes["fies_moderate"], homes["weight"]),
            "hh_any_internet": weighted_share(homes["any_internet"], homes["weight"]),
            "hh_smartphone": _hh_rate(hh[hh["quintile_label"].eq(quintile_label)], "smartphone"),
        }
        for sex, flag in (("men", people["male"]), ("women", people["female"])):
            group = people[flag]
            online = group[group["uses_internet"]]
            row[f"{sex}_internet"] = weighted_share(group["uses_internet"], group["weight"])
            row[f"{sex}_owns_phone"] = weighted_share(group["owns_phone"], group["weight"])
            row[f"{sex}_account"] = weighted_share(group["has_account"], group["weight"])
            row[f"{sex}_health_info_online"] = (
                weighted_share(online["sought_health_info"], online["weight"]) if len(online) else float("nan")
            )
        row["internet_gap"] = row["men_internet"] - row["women_internet"]
        row["phone_ownership_gap"] = row["men_owns_phone"] - row["women_owns_phone"]
        row["account_gap"] = row["men_account"] - row["women_account"]
        story_rows.append(row)
    story = pd.DataFrame(story_rows)
    story.to_csv(TAB / "story_by_consumption_quintile.csv", index=False)

    gap_plot = story.melt(
        id_vars="quintile",
        value_vars=["internet_gap", "phone_ownership_gap", "account_gap"],
        var_name="gap",
        value_name="value",
    )
    gap_plot["gap"] = gap_plot["gap"].map(
        {
            "internet_gap": "Internet use, men minus women",
            "phone_ownership_gap": "Phone ownership, men minus women",
            "account_gap": "Account ownership, men minus women",
        }
    )
    fig, ax = plt.subplots(figsize=(9, 5.2))
    sns.lineplot(data=gap_plot, x="quintile", y="value", hue="gap", marker="o", ax=ax)
    ax.axhline(0, color="#888888", linewidth=1)
    ax.set_xlabel("")
    ax.set_ylabel("Percentage-point gap")
    ax.set_title("Internet use converges. The account gap widens.")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(title="")
    _save(fig, "16_gaps_by_quintile.png")

    level_plot = story.melt(
        id_vars="quintile",
        value_vars=[
            "women_internet",
            "men_internet",
            "women_owns_phone",
            "men_owns_phone",
            "women_account",
            "men_account",
        ],
        var_name="series",
        value_name="rate",
    )
    level_plot["series"] = level_plot["series"].map(
        {
            "women_internet": "Women: uses internet",
            "men_internet": "Men: uses internet",
            "women_owns_phone": "Women: owns a phone",
            "men_owns_phone": "Men: owns a phone",
            "women_account": "Women: bank or mobile-money account",
            "men_account": "Men: bank or mobile-money account",
        }
    )
    fig, ax = plt.subplots(figsize=(11, 5.6))
    sns.lineplot(data=level_plot, x="quintile", y="rate", hue="series", marker="o", ax=ax)
    ax.set_xlabel("")
    ax.set_ylabel("Weighted share of adults 15+")
    ax.set_title("Richer households use the internet more. Women still own less.")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(title="", fontsize=8, ncol=2)
    _save(fig, "16b_digital_levels_by_quintile.png")

    fig, ax = plt.subplots(figsize=(8.5, 5))
    fies_plot = story.melt(
        id_vars="quintile",
        value_vars=["fies_moderate", "hh_any_internet"],
        var_name="indicator",
        value_name="rate",
    )
    fies_plot["indicator"] = fies_plot["indicator"].map(
        {
            "fies_moderate": "Moderate or severe food insecurity",
            "hh_any_internet": "Household has an internet user",
        }
    )
    sns.lineplot(data=fies_plot, x="quintile", y="rate", hue="indicator", marker="o", ax=ax)
    ax.set_xlabel("")
    ax.set_ylabel("Weighted household share")
    ax.set_title("Food insecurity falls, and connectivity rises, with consumption rank")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(title="")
    _save(fig, "17_fies_internet_by_quintile.png")

    profile = _profile_table(hh, person)
    profile.to_csv(TAB / "ghani_profile_by_quintile_region.csv", index=False)
    further = _further_cuts(hh, adults)

    pop_w = hh["weight"] * hh["hh_size"]
    summary = {
        "weighted_monthly_hh_consumption": weighted_mean(hh["monthly_consumption"], hh["weight"]),
        "weighted_monthly_pc_consumption": weighted_mean(hh["pc_monthly"], pop_w),
        "pbs_monthly_hh_consumption": 79150,
        "pbs_monthly_pc_consumption": 13240,
        "quintile_bounds": bounds.to_dict(orient="records"),
        "q1_fies": float(story.loc[story["quintile"].eq("Q1 poorest"), "fies_moderate"].iloc[0]),
        "q5_fies": float(story.loc[story["quintile"].eq("Q5 richest"), "fies_moderate"].iloc[0]),
        "q1_hh_internet": float(story.loc[story["quintile"].eq("Q1 poorest"), "hh_any_internet"].iloc[0]),
        "q5_hh_internet": float(story.loc[story["quintile"].eq("Q5 richest"), "hh_any_internet"].iloc[0]),
        "q1_women_internet": float(story.loc[story["quintile"].eq("Q1 poorest"), "women_internet"].iloc[0]),
        "q5_women_internet": float(story.loc[story["quintile"].eq("Q5 richest"), "women_internet"].iloc[0]),
        "q1_men_internet": float(story.loc[story["quintile"].eq("Q1 poorest"), "men_internet"].iloc[0]),
        "q5_men_internet": float(story.loc[story["quintile"].eq("Q5 richest"), "men_internet"].iloc[0]),
        "q1_women_phone": float(story.loc[story["quintile"].eq("Q1 poorest"), "women_owns_phone"].iloc[0]),
        "q5_women_phone": float(story.loc[story["quintile"].eq("Q5 richest"), "women_owns_phone"].iloc[0]),
        "q1_men_phone": float(story.loc[story["quintile"].eq("Q1 poorest"), "men_owns_phone"].iloc[0]),
        "q5_men_phone": float(story.loc[story["quintile"].eq("Q5 richest"), "men_owns_phone"].iloc[0]),
        "q1_women_account": float(story.loc[story["quintile"].eq("Q1 poorest"), "women_account"].iloc[0]),
        "q5_women_account": float(story.loc[story["quintile"].eq("Q5 richest"), "women_account"].iloc[0]),
        "q1_men_account": float(story.loc[story["quintile"].eq("Q1 poorest"), "men_account"].iloc[0]),
        "q5_men_account": float(story.loc[story["quintile"].eq("Q5 richest"), "men_account"].iloc[0]),
        "q1_women_health": float(story.loc[story["quintile"].eq("Q1 poorest"), "women_health_info_online"].iloc[0]),
        "q5_women_health": float(story.loc[story["quintile"].eq("Q5 richest"), "women_health_info_online"].iloc[0]),
        "q1_men_health": float(story.loc[story["quintile"].eq("Q1 poorest"), "men_health_info_online"].iloc[0]),
        "q5_men_health": float(story.loc[story["quintile"].eq("Q5 richest"), "men_health_info_online"].iloc[0]),
        "food_share_q1": float(
            engel.loc[engel["quintile"].eq("Q1 poorest") & engel["category"].eq("Food"), "share"].iloc[0]
        ),
        "food_share_q5": float(
            engel.loc[engel["quintile"].eq("Q5 richest") & engel["category"].eq("Food"), "share"].iloc[0]
        ),
        "durable_q1": {
            row["item"]: row["rate"]
            for row in durables[durables["quintile"].eq("Q1 poorest")].to_dict(orient="records")
        },
        "durable_q5": {
            row["item"]: row["rate"]
            for row in durables[durables["quintile"].eq("Q5 richest")].to_dict(orient="records")
        },
        "durable_all": {
            row["item"]: row["rate"]
            for row in durables[durables["quintile"].eq("All")].to_dict(orient="records")
        },
    }
    summary.update(further)
    return summary


def _further_cuts(hh: pd.DataFrame, adults: pd.DataFrame) -> dict:
    adults = adults.copy()
    adults["college"] = adults["s2bq05"].between(12, 24)
    adults["paid_work"] = adults["s1bq02"].isin(PAID_WORK)
    adults["housekeeping"] = adults["s1bq02"].eq(12)
    adults["age_15_24"] = adults["age"].between(15, 24)

    region_rows = []
    for region in ["Rural", "Urban"]:
        for quintile_label in QUINTILE_ORDER:
            part = adults[adults["region_name"].eq(region) & adults["quintile_label"].eq(quintile_label)]
            row = {"region": region, "quintile": quintile_label, "n_adults": int(len(part))}
            for sex, flag in (("men", part["male"]), ("women", part["female"])):
                group = part[flag]
                row[f"{sex}_internet"] = _hh_rate(group, "uses_internet")
                row[f"{sex}_owns_phone"] = _hh_rate(group, "owns_phone")
                row[f"{sex}_owns_smartphone"] = _hh_rate(group, "owns_smartphone")
                row[f"{sex}_account"] = _hh_rate(group, "has_account")
            row["account_gap"] = row["men_account"] - row["women_account"]
            region_rows.append(row)
    region_story = pd.DataFrame(region_rows)
    region_story.to_csv(TAB / "story_by_quintile_region.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, region in zip(axes, ["Rural", "Urban"]):
        part = region_story[region_story["region"].eq(region)].melt(
            id_vars="quintile",
            value_vars=["men_account", "women_account", "men_internet", "women_internet"],
            var_name="series",
            value_name="rate",
        )
        part["series"] = part["series"].map(
            {
                "men_account": "Men: account",
                "women_account": "Women: account",
                "men_internet": "Men: internet use",
                "women_internet": "Women: internet use",
            }
        )
        sns.lineplot(data=part, x="quintile", y="rate", hue="series", marker="o", ax=ax)
        ax.set_title(region)
        ax.set_xlabel("")
        ax.set_ylabel("Weighted share of adults 15+")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
        ax.legend(title="", fontsize=8)
    fig.suptitle("Internet use converges in both places. Women's accounts stay low.")
    _save(fig, "18_internet_account_by_region_quintile.png")

    online_rows = []
    for quintile_label in QUINTILE_ORDER:
        part = adults[adults["quintile_label"].eq(quintile_label)]
        row = {"quintile": quintile_label}
        for sex, flag in (("men", part["male"]), ("women", part["female"])):
            online = part[flag & part["uses_internet"]]
            row[f"{sex}_online_no_account"] = _hh_rate(online.assign(flag=~online["has_account"]), "flag")
            row[f"{sex}_online_no_phone"] = _hh_rate(online.assign(flag=~online["owns_phone"]), "flag")
            row[f"{sex}_smartphone"] = _hh_rate(part[flag], "owns_smartphone")
            row[f"{sex}_bank_only"] = weighted_share(part.loc[flag, "s2cq15"].eq(1).astype(float), part.loc[flag, "weight"])
            row[f"{sex}_mobile_only"] = weighted_share(part.loc[flag, "s2cq15"].eq(2).astype(float), part.loc[flag, "weight"])
        online_rows.append(row)
    online = pd.DataFrame(online_rows)
    online.to_csv(TAB / "online_exclusion_by_quintile.csv", index=False)

    fig, ax = plt.subplots(figsize=(9, 5.2))
    plot = online.melt(
        id_vars="quintile",
        value_vars=["women_online_no_account", "women_online_no_phone", "men_online_no_account"],
        var_name="series",
        value_name="rate",
    )
    plot["series"] = plot["series"].map(
        {
            "women_online_no_account": "Online women with no account",
            "women_online_no_phone": "Online women with no phone of their own",
            "men_online_no_account": "Online men with no account",
        }
    )
    sns.lineplot(data=plot, x="quintile", y="rate", hue="series", marker="o", ax=ax)
    ax.set_xlabel("")
    ax.set_ylabel("Weighted share of adults already online")
    ax.set_title("Being online still leaves most women without an account")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(title="")
    _save(fig, "19_online_exclusion_by_quintile.png")

    status_rows = []
    q5 = adults[adults["quintile_label"].eq("Q5 richest")]
    slices = [
        ("All Q5", q5),
        ("College", q5[q5["college"]]),
        ("No college", q5[~q5["college"]]),
        ("Paid work", q5[q5["paid_work"]]),
        ("Housekeeping", q5[q5["housekeeping"]]),
        ("Age 15-24", q5[q5["age_15_24"]]),
    ]
    for label, part in slices:
        for sex, flag in (("men", part["male"]), ("women", part["female"])):
            group = part[flag]
            status_rows.append(
                {
                    "group": label,
                    "sex": sex,
                    "n": int(len(group)),
                    "internet": _hh_rate(group, "uses_internet"),
                    "owns_phone": _hh_rate(group, "owns_phone"),
                    "account": _hh_rate(group, "has_account"),
                }
            )
    status = pd.DataFrame(status_rows)
    status.to_csv(TAB / "q5_digital_by_status.csv", index=False)

    women_account_hh = set(adults.loc[adults["female"] & adults["has_account"], "hhcode"])
    connected_rows = []
    fies = hh[hh["fies_complete"].fillna(False)]
    for quintile_label in QUINTILE_ORDER:
        homes = hh[hh["quintile_label"].eq(quintile_label)]
        connected = homes[homes["any_internet"].eq(True)]
        no_woman_account = ~connected["hhcode"].isin(women_account_hh)
        risk = fies[fies["quintile_label"].eq(quintile_label)]
        offline = risk[risk["any_internet"].eq(False)]
        online_homes = risk[risk["any_internet"].eq(True)]
        connected_rows.append(
            {
                "quintile": quintile_label,
                "connected_hh_no_woman_account": _hh_rate(
                    connected.assign(flag=no_woman_account),
                    "flag",
                ),
                "joint_risk": weighted_share(risk["joint_risk"].astype(float), risk["weight"]),
                "fies_offline": weighted_share(offline["fies_moderate"], offline["weight"]) if len(offline) else float("nan"),
                "fies_online": weighted_share(online_homes["fies_moderate"], online_homes["weight"]) if len(online_homes) else float("nan"),
                "broker": weighted_share(homes["information_broker"].astype(float), homes["weight"]),
            }
        )
    connected = pd.DataFrame(connected_rows)
    connected.to_csv(TAB / "connected_households_by_quintile.csv", index=False)

    offline = adults[adults["uses_internet"].eq(False)]
    reason_rows = []
    reasons = {
        "Do not need it": "s2cq141",
        "Do not know how": "s2cq142",
        "Cost too high": "s2cq143",
        "Not available in area": "s2cq145",
        "Cultural reasons": "s2cq146",
        "Not allowed": "s2cq148",
    }
    for quintile_label in ["Q1 poorest", "Q5 richest"]:
        for sex, flag_name in (("men", "male"), ("women", "female")):
            group = offline[offline["quintile_label"].eq(quintile_label) & offline[flag_name]]
            for reason, col in reasons.items():
                reason_rows.append(
                    {
                        "quintile": quintile_label,
                        "sex": sex,
                        "reason": reason,
                        "share": weighted_share(group[col].notna().astype(float), group["weight"]),
                        "n": int(len(group)),
                    }
                )
    pd.DataFrame(reason_rows).to_csv(TAB / "offline_reasons_by_quintile_sex.csv", index=False)

    def grab(frame: pd.DataFrame, **filters: str) -> pd.Series:
        part = frame
        for col, value in filters.items():
            part = part[part[col].eq(value)]
        return part.iloc[0]

    q5_status_women = status[status["sex"].eq("women")].set_index("group")
    q5_status_men = status[status["sex"].eq("men")].set_index("group")
    return {
        "q5_rural_women_account": float(grab(region_story, region="Rural", quintile="Q5 richest")["women_account"]),
        "q5_rural_men_account": float(grab(region_story, region="Rural", quintile="Q5 richest")["men_account"]),
        "q5_urban_women_account": float(grab(region_story, region="Urban", quintile="Q5 richest")["women_account"]),
        "q5_urban_men_account": float(grab(region_story, region="Urban", quintile="Q5 richest")["men_account"]),
        "q1_rural_account_gap": float(grab(region_story, region="Rural", quintile="Q1 poorest")["account_gap"]),
        "q5_rural_account_gap": float(grab(region_story, region="Rural", quintile="Q5 richest")["account_gap"]),
        "q1_urban_account_gap": float(grab(region_story, region="Urban", quintile="Q1 poorest")["account_gap"]),
        "q5_urban_account_gap": float(grab(region_story, region="Urban", quintile="Q5 richest")["account_gap"]),
        "q1_women_online_no_account": float(online.loc[online["quintile"].eq("Q1 poorest"), "women_online_no_account"].iloc[0]),
        "q5_women_online_no_account": float(online.loc[online["quintile"].eq("Q5 richest"), "women_online_no_account"].iloc[0]),
        "q5_men_online_no_account": float(online.loc[online["quintile"].eq("Q5 richest"), "men_online_no_account"].iloc[0]),
        "q1_women_online_no_phone": float(online.loc[online["quintile"].eq("Q1 poorest"), "women_online_no_phone"].iloc[0]),
        "q5_women_online_no_phone": float(online.loc[online["quintile"].eq("Q5 richest"), "women_online_no_phone"].iloc[0]),
        "q5_women_smartphone": float(online.loc[online["quintile"].eq("Q5 richest"), "women_smartphone"].iloc[0]),
        "q5_men_smartphone": float(online.loc[online["quintile"].eq("Q5 richest"), "men_smartphone"].iloc[0]),
        "q5_women_mobile_only": float(online.loc[online["quintile"].eq("Q5 richest"), "women_mobile_only"].iloc[0]),
        "q5_men_mobile_only": float(online.loc[online["quintile"].eq("Q5 richest"), "men_mobile_only"].iloc[0]),
        "q5_college_women_account": float(q5_status_women.loc["College", "account"]),
        "q5_college_men_account": float(q5_status_men.loc["College", "account"]),
        "q5_paid_women_account": float(q5_status_women.loc["Paid work", "account"]),
        "q5_housekeeping_women_account": float(q5_status_women.loc["Housekeeping", "account"]),
        "q5_young_women_internet": float(q5_status_women.loc["Age 15-24", "internet"]),
        "q5_young_women_phone": float(q5_status_women.loc["Age 15-24", "owns_phone"]),
        "q5_young_women_account": float(q5_status_women.loc["Age 15-24", "account"]),
        "q5_connected_no_woman_account": float(
            connected.loc[connected["quintile"].eq("Q5 richest"), "connected_hh_no_woman_account"].iloc[0]
        ),
        "q1_joint_risk": float(connected.loc[connected["quintile"].eq("Q1 poorest"), "joint_risk"].iloc[0]),
        "q5_joint_risk": float(connected.loc[connected["quintile"].eq("Q5 richest"), "joint_risk"].iloc[0]),
        "q5_fies_offline": float(connected.loc[connected["quintile"].eq("Q5 richest"), "fies_offline"].iloc[0]),
        "q5_fies_online": float(connected.loc[connected["quintile"].eq("Q5 richest"), "fies_online"].iloc[0]),
        "q5_broker": float(connected.loc[connected["quintile"].eq("Q5 richest"), "broker"].iloc[0]),
    }


def _profile_table(hh: pd.DataFrame, person: pd.DataFrame) -> pd.DataFrame:
    edu = pd.read_parquet(CLEAN / "sec_2ab_education.parquet", columns=["hhcode", "s2bq05"])
    edu["college"] = edu["s2bq05"].between(12, 24)
    college = edu.groupby("hhcode")["college"].max().rename("any_college")

    earners = (
        person.groupby("hhcode")["working"].sum().rename("n_earners")
        if "working" in person.columns
        else None
    )
    transfers = pd.read_parquet(CLEAN / "sec_8a.parquet", columns=["hhcode", "code", "c02"])
    transfers["code"] = transfers["code"].astype(int)
    remittance_codes = {802, 805, 806, 807, 808}
    remit = (
        transfers[transfers["code"].isin(remittance_codes)]
        .assign(amount=lambda d: pd.to_numeric(d["c02"], errors="coerce").fillna(0))
        .groupby("hhcode")["amount"]
        .sum()
        .gt(0)
        .rename("any_remittance")
    )

    base = hh.merge(college, on="hhcode", how="left")
    if earners is not None:
        base = base.merge(earners, on="hhcode", how="left")
    base = base.merge(remit, on="hhcode", how="left")
    base["any_college"] = base["any_college"].eq(True)
    base["any_remittance"] = base["any_remittance"].eq(True)
    base["n_earners"] = base["n_earners"].fillna(0)

    rows = []
    groups = [("All", "All", base)]
    for region, region_part in base.groupby("region_name"):
        groups.append((region, "All", region_part))
    for quintile_label, qpart in base.groupby("quintile_label"):
        groups.append(("All", quintile_label, qpart))
        for region, region_part in qpart.groupby("region_name"):
            groups.append((region, quintile_label, region_part))

    for region, quintile_label, part in groups:
        rows.append(
            {
                "region": region,
                "quintile": quintile_label,
                "n": int(len(part)),
                "hh_size": weighted_mean(part["hh_size"], part["weight"]),
                "rooms": weighted_mean(part["rooms"], part["weight"]),
                "owner_occupied": _hh_rate(part, "owner_occupied"),
                "flush_toilet": _hh_rate(part, "flush_toilet"),
                "gas_cooking": _hh_rate(part, "gas_cooking"),
                "any_college": _hh_rate(part, "any_college"),
                "n_earners": weighted_mean(part["n_earners"], part["weight"]),
                "any_remittance": _hh_rate(part, "any_remittance"),
                "smartphone": _hh_rate(part, "smartphone"),
                "monthly_pc": weighted_mean(part["pc_monthly"], part["weight"] * part["hh_size"]),
            }
        )
    return pd.DataFrame(rows)
