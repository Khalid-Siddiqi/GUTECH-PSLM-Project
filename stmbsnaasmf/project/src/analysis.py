"""Exploration, networks, retrieval, models, and figures."""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import seaborn as sns
import shap
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    roc_auc_score,
    RocCurveDisplay,
    PrecisionRecallDisplay,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .config import FIG, MODEL_DIR, TAB, ensure_dirs
from .features import weighted_mean, weighted_rate_ci, weighted_share

sns.set_theme(style="whitegrid", context="talk")
PALETTE = ["#1f4e79", "#c47b2b", "#2f6f4e", "#8c3a4a", "#4c4c4c"]


def _save(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=160, bbox_inches="tight")
    plt.close(fig)


def group_weighted(df: pd.DataFrame, group: str, flag: str) -> pd.DataFrame:
    rows = []
    for key, part in df.groupby(group, dropna=False):
        rows.append(
            {
                group: key,
                "n": int(len(part)),
                "weighted_rate": weighted_share(part[flag].fillna(False), part["weight"]),
            }
        )
    return pd.DataFrame(rows).sort_values("weighted_rate", ascending=False)


def explore(hh: pd.DataFrame, person: pd.DataFrame) -> dict:
    model_df = hh[hh["fies_complete"].fillna(False)].copy()
    adults = person[person["ict_eligible_compare"]].copy()

    summary = {
        "weighted_fies_moderate": weighted_share(model_df["fies_moderate"], model_df["weight"]),
        "weighted_fies_severe": weighted_share(model_df["fies_severe"], model_df["weight"]),
        "weighted_fies_score": weighted_mean(model_df["fies_score"], model_df["weight"]),
        "weighted_hh_any_internet": weighted_share(hh["any_internet"], hh["weight"]),
        "weighted_hh_disconnected": weighted_share(hh["digitally_disconnected"], hh["weight"]),
        "weighted_joint_risk": weighted_share(model_df["joint_risk"], model_df["weight"]),
        "fies_mod_if_any_internet": weighted_share(
            model_df.loc[model_df["any_internet"], "fies_moderate"],
            model_df.loc[model_df["any_internet"], "weight"],
        ),
        "fies_mod_if_disconnected": weighted_share(
            model_df.loc[model_df["digitally_disconnected"], "fies_moderate"],
            model_df.loc[model_df["digitally_disconnected"], "weight"],
        ),
        "adult_internet_male": weighted_share(
            adults.loc[adults["male"], "uses_internet"], adults.loc[adults["male"], "weight"]
        ),
        "adult_internet_female": weighted_share(
            adults.loc[adults["female"], "uses_internet"], adults.loc[adults["female"], "weight"]
        ),
        "adult_account_male": weighted_share(
            adults.loc[adults["male"], "has_account"], adults.loc[adults["male"], "weight"]
        ),
        "adult_account_female": weighted_share(
            adults.loc[adults["female"], "has_account"], adults.loc[adults["female"], "weight"]
        ),
        "adult_phone_use_male": weighted_share(
            adults.loc[adults["male"], "used_phone"], adults.loc[adults["male"], "weight"]
        ),
        "adult_phone_use_female": weighted_share(
            adults.loc[adults["female"], "used_phone"], adults.loc[adults["female"], "weight"]
        ),
        "adult_phone_own_male": weighted_share(
            adults.loc[adults["male"], "owns_phone"], adults.loc[adults["male"], "weight"]
        ),
        "adult_phone_own_female": weighted_share(
            adults.loc[adults["female"], "owns_phone"], adults.loc[adults["female"], "weight"]
        ),
        "adult_smart_own_male": weighted_share(
            adults.loc[adults["male"], "owns_smartphone"], adults.loc[adults["male"], "weight"]
        ),
        "adult_smart_own_female": weighted_share(
            adults.loc[adults["female"], "owns_smartphone"], adults.loc[adults["female"], "weight"]
        ),
        "women_online_no_account": weighted_share(
            adults.loc[adults["female"] & adults["uses_internet"], "no_account"],
            adults.loc[adults["female"] & adults["uses_internet"], "weight"],
        ),
        "men_online_no_account": weighted_share(
            adults.loc[adults["male"] & adults["uses_internet"], "no_account"],
            adults.loc[adults["male"] & adults["uses_internet"], "weight"],
        ),
        "health_info_male_users": weighted_share(
            adults.loc[adults["male"] & adults["uses_internet"], "sought_health_info"],
            adults.loc[adults["male"] & adults["uses_internet"], "weight"],
        ),
        "health_info_female_users": weighted_share(
            adults.loc[adults["female"] & adults["uses_internet"], "sought_health_info"],
            adults.loc[adults["female"] & adults["uses_internet"], "weight"],
        ),
        "health_info_mod_hh": weighted_share(
            model_df.loc[model_df["fies_moderate"], "any_health_info"],
            model_df.loc[model_df["fies_moderate"], "weight"],
        ),
        "health_info_secure_hh": weighted_share(
            model_df.loc[~model_df["fies_moderate"], "any_health_info"],
            model_df.loc[~model_df["fies_moderate"], "weight"],
        ),
        "broker_share": weighted_share(hh["information_broker"], hh["weight"]),
        "food_diversity_mod": weighted_mean(
            model_df.loc[model_df["fies_moderate"], "food_diversity"],
            model_df.loc[model_df["fies_moderate"], "weight"],
        ),
        "food_diversity_secure": weighted_mean(
            model_df.loc[~model_df["fies_moderate"], "food_diversity"],
            model_df.loc[~model_df["fies_moderate"], "weight"],
        ),
        "hh_child_diarrhoea": weighted_share(model_df["child_diarrhoea"].fillna(0).eq(1), model_df["weight"]),
        "hh_malaria_or_dengue": weighted_share(model_df["malaria_or_dengue"].fillna(0).eq(1), model_df["weight"]),
        "hh_smartphone": weighted_share(model_df["hh_smartphone"].fillna(False), model_df["weight"]),
        "hh_soap": weighted_share(model_df["uses_soap"].fillna(False), model_df["weight"]),
    }
    dia = model_df[model_df["child_diarrhoea"].fillna(0).eq(1)]
    summary["diarrhoea_consulted"] = weighted_share(dia["diarrhoea_consulted"].fillna(0).eq(1), dia["weight"])
    summary["diarrhoea_ors"] = weighted_share(dia["diarrhoea_ors"].fillna(0).eq(1), dia["weight"])
    summary["diarrhoea_consulted_online"] = weighted_share(
        dia.loc[dia["any_internet"], "diarrhoea_consulted"].fillna(0).eq(1),
        dia.loc[dia["any_internet"], "weight"],
    )
    summary["diarrhoea_consulted_offline"] = weighted_share(
        dia.loc[~dia["any_internet"], "diarrhoea_consulted"].fillna(0).eq(1),
        dia.loc[~dia["any_internet"], "weight"],
    )

    by_prov = group_weighted(model_df, "province_name", "fies_moderate")
    by_reg = group_weighted(model_df, "region_name", "fies_moderate")
    by_prov.to_csv(TAB / "fies_moderate_by_province.csv", index=False)
    by_reg.to_csv(TAB / "fies_moderate_by_region.csv", index=False)

    fig, ax = plt.subplots(figsize=(9, 5))
    order = by_prov.sort_values("weighted_rate")
    ax.barh(order["province_name"], order["weighted_rate"] * 100, color=PALETTE[0])
    ax.set_xlabel("Households with moderate or severe food insecurity (%)")
    ax.set_title("Food insecurity is a provincial story, not a national average")
    _save(fig, "01_fies_by_province.png")

    cross = (
        model_df.assign(
            access=np.where(model_df["any_internet"], "At least one internet user", "No internet user")
        )
        .groupby(["region_name", "access"], as_index=False)
        .apply(
            lambda g: pd.Series(
                {"rate": weighted_share(g["fies_moderate"], g["weight"]), "n": len(g)}
            ),
            include_groups=False,
        )
    )
    # groupby apply shape differs across pandas versions; recompute explicitly
    rows = []
    for (region, access), part in model_df.assign(
        access=np.where(model_df["any_internet"], "At least one internet user", "No internet user")
    ).groupby(["region_name", "access"]):
        rows.append(
            {
                "region_name": region,
                "access": access,
                "rate": weighted_share(part["fies_moderate"], part["weight"]),
                "n": len(part),
            }
        )
    cross = pd.DataFrame(rows)
    cross.to_csv(TAB / "fies_by_region_internet.csv", index=False)

    fig, ax = plt.subplots(figsize=(9, 5))
    sns.barplot(data=cross, x="region_name", y="rate", hue="access", palette=PALETTE[:2], ax=ax)
    ax.set_ylabel("Moderate or severe food insecurity")
    ax.set_xlabel("")
    ax.set_title("Disconnected households carry a much heavier food burden")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    _save(fig, "02_fies_by_internet_region.png")

    gender_specs = [
        ("Uses internet", "uses_internet", adults),
        ("Used a phone", "used_phone", adults),
        ("Owns a phone", "owns_phone", adults),
        ("Owns a smartphone", "owns_smartphone", adults),
        ("Has bank or mobile-money account", "has_account", adults),
    ]
    gender_rows = []
    ci_rows = []
    for label, col, base in gender_specs:
        for sex_flag, group in ((adults["male"], "Men 15+"), (adults["female"], "Women 15+")):
            part = base[sex_flag]
            stats = weighted_rate_ci(part[col], part["weight"])
            gender_rows.append({"group": group, "indicator": label, "rate": stats["rate"], "n": stats["n"]})
            ci_rows.append({"group": group, "indicator": label, **stats})
    gender = pd.DataFrame(gender_rows)
    gender.to_csv(TAB / "digital_gender_gap.csv", index=False)
    pd.DataFrame(ci_rows).to_csv(TAB / "digital_gender_gap_ci.csv", index=False)
    fig, ax = plt.subplots(figsize=(11, 5.5))
    sns.barplot(data=gender, x="indicator", y="rate", hue="group", palette=PALETTE[:2], ax=ax)
    ax.set_ylabel("Weighted share")
    ax.set_xlabel("")
    ax.set_title("Use is close. Ownership and accounts are not.")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.tick_params(axis="x", rotation=15)
    ax.legend(title="")
    _save(fig, "03_digital_gender_gap.png")

    region_rows = []
    for region_name, region_part in adults.groupby("region_name"):
        for sex_flag, group in ((region_part["male"], "Men 15+"), (region_part["female"], "Women 15+")):
            part = region_part[sex_flag]
            for label, col in (
                ("Uses internet", "uses_internet"),
                ("Owns a phone", "owns_phone"),
                ("Has bank or mobile-money account", "has_account"),
            ):
                stats = weighted_rate_ci(part[col], part["weight"])
                region_rows.append({"region": region_name, "group": group, "indicator": label, **stats})
    region_gender = pd.DataFrame(region_rows)
    region_gender.to_csv(TAB / "digital_gender_by_region.csv", index=False)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.8), sharey=True)
    for ax, label in zip(axes, ["Uses internet", "Owns a phone", "Has bank or mobile-money account"]):
        sns.barplot(
            data=region_gender[region_gender["indicator"].eq(label)],
            x="region",
            y="rate",
            hue="group",
            palette=PALETTE[:2],
            ax=ax,
        )
        ax.set_title(label)
        ax.set_xlabel("")
        ax.set_ylabel("Weighted share" if label == "Uses internet" else "")
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
        ax.legend(title="")
    fig.suptitle("The national internet near-tie holds in both rural and urban areas")
    _save(fig, "03b_digital_gender_by_region.png")

    online = adults[adults["uses_internet"]]
    online_rows = []
    for sex_flag, group in ((online["male"], "Men online"), (online["female"], "Women online")):
        part = online[sex_flag]
        stats = weighted_rate_ci(part["no_account"], part["weight"])
        online_rows.append({"group": group, "region": "All", **stats})
        for region_name, region_part in part.groupby("region_name"):
            stats = weighted_rate_ci(region_part["no_account"], region_part["weight"])
            online_rows.append({"group": group, "region": region_name, **stats})
    online_gap = pd.DataFrame(online_rows)
    online_gap.to_csv(TAB / "online_without_account.csv", index=False)
    fig, ax = plt.subplots(figsize=(8, 5))
    plot_online = online_gap[online_gap["region"].isin(["Rural", "Urban"])]
    sns.barplot(data=plot_online, x="region", y="rate", hue="group", palette=PALETTE[:2], ax=ax)
    ax.set_ylabel("Share with no bank or mobile-money account")
    ax.set_xlabel("")
    ax.set_title("Being online does not mean having an account")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    ax.legend(title="")
    _save(fig, "03c_online_without_account.png")

    health = pd.DataFrame(
        [
            {"panel": "People who used the internet", "group": "Men", "rate": summary["health_info_male_users"]},
            {"panel": "People who used the internet", "group": "Women", "rate": summary["health_info_female_users"]},
            {"panel": "Households", "group": "Food secure", "rate": summary["health_info_secure_hh"]},
            {"panel": "Households", "group": "Food insecure", "rate": summary["health_info_mod_hh"]},
        ]
    )
    health.to_csv(TAB / "health_information_seeking.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    people = health[health["panel"].eq("People who used the internet")]
    homes = health[health["panel"].eq("Households")]
    axes[0].bar(people["group"], people["rate"] * 100, color=[PALETTE[0], PALETTE[3]])
    axes[0].set_title("Among people online")
    axes[0].set_ylabel("Sought health information online (%)")
    axes[1].bar(homes["group"], homes["rate"] * 100, color=[PALETTE[2], PALETTE[1]])
    axes[1].set_title("Households: any member sought health info")
    fig.suptitle("Digital health information is used, and used unequally")
    _save(fig, "04_health_information.png")

    fig, ax = plt.subplots(figsize=(8, 5))
    plot_df = model_df[["fies_moderate", "food_diversity", "weight"]].dropna()
    sns.kdeplot(
        data=plot_df,
        x="food_diversity",
        hue="fies_moderate",
        common_norm=False,
        fill=True,
        palette={False: PALETTE[2], True: PALETTE[1]},
        ax=ax,
    )
    ax.set_xlabel("Distinct Part A food items in the last fortnight")
    ax.set_title("Food-insecure households buy a narrower basket")
    _save(fig, "05_food_diversity.png")

    reasons = {
        "Do not need it": "s2cq141",
        "Do not know how": "s2cq142",
        "Cost too high": "s2cq143",
        "Not available in area": "s2cq145",
        "Cultural reasons": "s2cq146",
        "Do not know what internet is": "s2cq147",
        "Not allowed": "s2cq148",
    }
    offline = person[person["no_internet"]].copy()
    reason_rows = []
    for label, col in reasons.items():
        reason_rows.append(
            {
                "reason": label,
                "share_of_offline": float(offline[col].notna().mean()),
                "n": int(offline[col].notna().sum()),
            }
        )
    reason_df = pd.DataFrame(reason_rows).sort_values("share_of_offline")
    reason_df.to_csv(TAB / "reasons_no_internet.csv", index=False)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(reason_df["reason"], reason_df["share_of_offline"] * 100, color=PALETTE[0])
    ax.set_xlabel("Share of people offline who cited this reason (%)")
    ax.set_title("Why people stayed offline: demand, skills, and price")
    _save(fig, "06_reasons_offline.png")

    # overlapping deprivation
    model_df["profile"] = np.select(
        [
            model_df["fies_moderate"] & model_df["digitally_disconnected"],
            model_df["fies_moderate"] & ~model_df["digitally_disconnected"],
            ~model_df["fies_moderate"] & model_df["digitally_disconnected"],
        ],
        ["Food insecure and offline", "Food insecure, some internet", "Food secure but offline"],
        default="Food secure and connected",
    )
    profile = group_weighted(model_df, "profile", "fies_complete")
    # weighted composition
    comp = []
    total_w = model_df["weight"].sum()
    for name, part in model_df.groupby("profile"):
        comp.append({"profile": name, "weighted_share": float(part["weight"].sum() / total_w), "n": len(part)})
    comp_df = pd.DataFrame(comp).sort_values("weighted_share", ascending=False)
    comp_df.to_csv(TAB / "joint_deprivation_profiles.csv", index=False)
    fig, ax = plt.subplots(figsize=(9, 5))
    order = comp_df.sort_values("weighted_share")
    ax.barh(order["profile"], order["weighted_share"] * 100, color=PALETTE[0])
    ax.set_xlabel("Weighted share of households (%)")
    ax.set_title("Food and connectivity split households into four Pakistans")
    _save(fig, "07_joint_profiles.png")

    pd.Series(summary).to_csv(TAB / "headline_metrics.csv", header=["value"])
    return summary


def draw_example_networks(person: pd.DataFrame, hh: pd.DataFrame, roster_path) -> dict:
    roster = pd.read_parquet(
        roster_path,
        columns=["hhcode", "idc", "s1aq02", "s1aq03", "s1aq51", "s1aq07", "s1aq08", "s1aq09"],
    )
    examples = {}
    picks = []
    broker = hh[hh["information_broker"] & hh["fies_moderate"].fillna(False) & hh["hh_size"].between(5, 8)]
    connected = hh[hh["any_internet"] & ~hh["fies_moderate"].fillna(True) & hh["hh_size"].between(5, 8)]
    if len(broker):
        picks.append(("food_insecure_broker", int(broker.sort_values(["hh_size", "hhcode"]).iloc[len(broker) // 2]["hhcode"])))
    if len(connected):
        picks.append(("food_secure_connected", int(connected.sort_values("hh_size").iloc[len(connected) // 2]["hhcode"])))

    rel = {
        1: "head",
        2: "spouse",
        3: "child",
        4: "grandchild",
        5: "parent",
        11: "grandparent",
    }
    for tag, hhcode in picks:
        members = roster[roster["hhcode"].eq(hhcode)].copy()
        g = nx.Graph()
        for row in members.itertuples(index=False):
            g.add_node(
                int(row.idc),
                sex="F" if row.s1aq03 == 2 else "M",
                age=int(row.s1aq51) if pd.notna(row.s1aq51) else None,
                role=rel.get(int(row.s1aq02), "kin"),
            )
        ids = set(members["idc"].astype(int))
        for row in members.itertuples(index=False):
            for col, kind in (("s1aq07", "spouse"), ("s1aq08", "parent"), ("s1aq09", "parent")):
                other = getattr(row, col)
                if pd.notna(other) and 0 < int(other) < 98 and int(other) in ids and int(other) != int(row.idc):
                    g.add_edge(int(row.idc), int(other), kind=kind)
        internet_ids = set(
            person.loc[person["hhcode"].eq(hhcode) & person["uses_internet"], "idc"].dropna().astype(int)
        )
        fig, ax = plt.subplots(figsize=(8, 6))
        pos = nx.spring_layout(g, seed=7, k=0.8)
        colors = ["#c47b2b" if n in internet_ids else "#1f4e79" for n in g.nodes]
        labels = {
            n: f"{g.nodes[n]['role']}\n{g.nodes[n]['sex']}{g.nodes[n]['age'] if g.nodes[n]['age'] is not None else ''}"
            for n in g.nodes
        }
        nx.draw_networkx(
            g,
            pos=pos,
            ax=ax,
            labels=labels,
            node_color=colors,
            font_size=8,
            font_color="white",
            node_size=1400,
            edge_color="#888888",
        )
        ax.set_title("Amber = used the internet. Edges = spouse or parent links.")
        ax.axis("off")
        _save(fig, f"08_network_{tag}.png")
        examples[tag] = {
            "hhcode": hhcode,
            "nodes": g.number_of_nodes(),
            "edges": g.number_of_edges(),
            "internet_members": len(internet_ids),
            "density": float(nx.density(g)) if g.number_of_nodes() > 1 else 0.0,
        }

    # national SNA summaries
    model_df = hh[hh["fies_complete"].fillna(False)]
    sna = {
        "mean_kin_density": weighted_mean(hh["kin_density"], hh["weight"]),
        "mean_isolate_share": weighted_mean(hh["kin_isolate_share"], hh["weight"]),
        "fies_mod_three_gen": weighted_share(
            model_df.loc[model_df["three_generation"].eq(1), "fies_moderate"],
            model_df.loc[model_df["three_generation"].eq(1), "weight"],
        ),
        "fies_mod_not_three_gen": weighted_share(
            model_df.loc[model_df["three_generation"].eq(0), "fies_moderate"],
            model_df.loc[model_df["three_generation"].eq(0), "weight"],
        ),
        "fies_mod_broker": weighted_share(
            model_df.loc[model_df["information_broker"], "fies_moderate"],
            model_df.loc[model_df["information_broker"], "weight"],
        ),
        "fies_mod_no_broker": weighted_share(
            model_df.loc[~model_df["information_broker"], "fies_moderate"],
            model_df.loc[~model_df["information_broker"], "weight"],
        ),
        "examples": examples,
    }
    fig, ax = plt.subplots(figsize=(8, 5))
    dens = model_df[["kin_density", "fies_moderate"]].dropna()
    sns.boxplot(
        data=dens,
        x="fies_moderate",
        y="kin_density",
        hue="fies_moderate",
        palette={False: PALETTE[2], True: PALETTE[1]},
        legend=False,
        ax=ax,
    )
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Food secure / mild", "Moderate or severe"])
    ax.set_xlabel("")
    ax.set_ylabel("Kinship density inside the household")
    ax.set_title("Household kinship structure and food insecurity")
    _save(fig, "09_kinship_density.png")
    return sna


def retrieve_similar(hh: pd.DataFrame, food_items: pd.DataFrame) -> dict:
    model_df = hh[hh["fies_complete"].fillna(False)].copy()
    docs = (
        food_items.groupby("hhcode")["itc"]
        .apply(lambda s: " ".join(f"item{int(v)}" for v in sorted(set(s))))
        .rename("document")
    )
    model_df = model_df.merge(docs, on="hhcode", how="left")
    model_df["document"] = model_df["document"].fillna("")

    vectorizer = TfidfVectorizer(min_df=20)
    matrix = vectorizer.fit_transform(model_df["document"])
    nn = NearestNeighbors(n_neighbors=11, metric="cosine")
    nn.fit(matrix)

    base_rate = float(model_df["fies_moderate"].mean())
    # query: food-insecure, offline, rural households
    query_mask = (
        model_df["fies_moderate"]
        & model_df["digitally_disconnected"]
        & model_df["region_name"].eq("Rural")
    )
    query_idx = np.flatnonzero(query_mask.to_numpy())
    if len(query_idx) == 0:
        query_idx = np.flatnonzero(model_df["fies_moderate"].to_numpy())
    rng = np.random.default_rng(42)
    sample_q = rng.choice(query_idx, size=min(200, len(query_idx)), replace=False)

    distances, indices = nn.kneighbors(matrix[sample_q])
    hits = []
    example = None
    moderate = model_df["fies_moderate"].to_numpy()
    offline = model_df["digitally_disconnected"].to_numpy()
    for qi, neigh in zip(sample_q, indices):
        retrieved = [j for j in neigh if j != qi][:10]
        hits.append(
            {
                "precision_fies": float(moderate[retrieved].mean()),
                "precision_offline": float(offline[retrieved].mean()),
            }
        )
        if example is None:
            example = {
                "query_hhcode": int(model_df.iloc[qi]["hhcode"]),
                "query_province": str(model_df.iloc[qi]["province_name"]),
                "query_region": str(model_df.iloc[qi]["region_name"]),
                "query_food_items": int(model_df.iloc[qi]["food_diversity"])
                if pd.notna(model_df.iloc[qi]["food_diversity"])
                else None,
                "neighbors": [
                    {
                        "hhcode": int(model_df.iloc[j]["hhcode"]),
                        "province": str(model_df.iloc[j]["province_name"]),
                        "region": str(model_df.iloc[j]["region_name"]),
                        "fies_moderate": bool(model_df.iloc[j]["fies_moderate"]),
                        "offline": bool(model_df.iloc[j]["digitally_disconnected"]),
                        "food_diversity": None
                        if pd.isna(model_df.iloc[j]["food_diversity"])
                        else int(model_df.iloc[j]["food_diversity"]),
                    }
                    for j in retrieved
                ],
            }

    hit_df = pd.DataFrame(hits)
    result = {
        "n_queries": int(len(hit_df)),
        "base_moderate_rate": base_rate,
        "mean_precision_at_10_fies": float(hit_df["precision_fies"].mean()),
        "mean_precision_at_10_offline": float(hit_df["precision_offline"].mean()),
        "lift_fies": float(hit_df["precision_fies"].mean() / base_rate) if base_rate else None,
        "example": example,
        "vocab_size": int(len(vectorizer.vocabulary_)),
    }
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.bar(
        ["All households", "Retrieved neighbours"],
        [base_rate * 100, result["mean_precision_at_10_fies"] * 100],
        color=[PALETTE[4], PALETTE[1]],
    )
    ax.set_ylabel("Moderate or severe food insecurity (%)")
    ax.set_title("Similar food baskets retrieve similar hunger risk")
    _save(fig, "10_retrieval_lift.png")
    pd.DataFrame(example["neighbors"]).to_csv(TAB / "retrieval_example_neighbors.csv", index=False)
    return result


MODEL_FEATURES_NUM = [
    "hh_size",
    "dependency_ratio",
    "mean_age",
    "n_children",
    "female_head",
    "three_generation",
    "kin_density",
    "kin_isolate_share",
    "share_internet",
    "share_account",
    "share_literate",
    "share_working",
    "women_internet",
    "women_account",
    "internet_gender_gap",
    "rooms_per_person",
    "food_diversity",
    "food_protein_items",
    "food_fruit",
    "woman_food_voice",
    "tb_curable_known_share",
]
MODEL_FEATURES_BOOL = [
    "hh_internet_facility",
    "hh_smartphone",
    "solid_cooking_fuel",
    "improved_water",
    "flush_toilet",
    "uses_soap",
    "information_broker",
    "any_digital_work",
    "child_diarrhoea",
    "malaria_or_dengue",
]
MODEL_FEATURES_CAT = ["province_name", "region_name"]


def train_models(hh: pd.DataFrame) -> dict:
    df = hh[hh["fies_complete"].fillna(False)].copy()
    feature_cols = MODEL_FEATURES_NUM + MODEL_FEATURES_BOOL + MODEL_FEATURES_CAT
    X = df[feature_cols].copy()
    for col in MODEL_FEATURES_BOOL:
        X[col] = X[col].astype(float)
    y = df["fies_moderate"].astype(int)
    groups = df["prcode"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_idx, test_idx = next(splitter.split(X, y, groups))
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

    numeric = MODEL_FEATURES_NUM + MODEL_FEATURES_BOOL
    pre = ColumnTransformer(
        [
            ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), numeric),
            (
                "cat",
                Pipeline(
                    [
                        ("imp", SimpleImputer(strategy="most_frequent")),
                        ("oh", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                MODEL_FEATURES_CAT,
            ),
        ]
    )
    logit = Pipeline(
        [
            ("pre", pre),
            (
                "clf",
                LogisticRegression(max_iter=400, class_weight="balanced", random_state=42),
            ),
        ]
    )
    logit.fit(X_train, y_train)
    logit_prob = logit.predict_proba(X_test)[:, 1]

    # LightGBM on imputed numeric + one-hot, without scaling
    cat_train = pd.get_dummies(X_train[MODEL_FEATURES_CAT], dummy_na=True)
    cat_test = pd.get_dummies(X_test[MODEL_FEATURES_CAT], dummy_na=True)
    cat_test = cat_test.reindex(columns=cat_train.columns, fill_value=0)
    num_train = X_train[numeric].apply(pd.to_numeric, errors="coerce")
    num_test = X_test[numeric].apply(pd.to_numeric, errors="coerce")
    medians = num_train.median()
    num_train = num_train.fillna(medians)
    num_test = num_test.fillna(medians)
    lgb_train = pd.concat([num_train.reset_index(drop=True), cat_train.reset_index(drop=True)], axis=1)
    lgb_test = pd.concat([num_test.reset_index(drop=True), cat_test.reset_index(drop=True)], axis=1)
    lgb_train.columns = lgb_train.columns.astype(str)
    lgb_test.columns = lgb_test.columns.astype(str)

    gbm = LGBMClassifier(
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=31,
        subsample=0.8,
        colsample_bytree=0.8,
        class_weight="balanced",
        random_state=42,
        verbose=-1,
    )
    gbm.fit(lgb_train, y_train.reset_index(drop=True))
    gbm_prob = gbm.predict_proba(lgb_test)[:, 1]
    gbm_pred = (gbm_prob >= 0.5).astype(int)

    metrics = {
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "n_train_psu": int(groups.iloc[train_idx].nunique()),
        "n_test_psu": int(groups.iloc[test_idx].nunique()),
        "split": "GroupShuffleSplit by prcode",
        "positive_rate_test": float(y_test.mean()),
        "logit_roc_auc": float(roc_auc_score(y_test, logit_prob)),
        "logit_pr_auc": float(average_precision_score(y_test, logit_prob)),
        "gbm_roc_auc": float(roc_auc_score(y_test, gbm_prob)),
        "gbm_pr_auc": float(average_precision_score(y_test, gbm_prob)),
        "gbm_report": classification_report(y_test, gbm_pred, output_dict=True),
    }

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    RocCurveDisplay.from_predictions(y_test, gbm_prob, ax=axes[0], name="LightGBM")
    RocCurveDisplay.from_predictions(y_test, logit_prob, ax=axes[0], name="Logistic")
    axes[0].set_title("ROC: who is food insecure?")
    PrecisionRecallDisplay.from_predictions(y_test, gbm_prob, ax=axes[1], name="LightGBM")
    PrecisionRecallDisplay.from_predictions(y_test, logit_prob, ax=axes[1], name="Logistic")
    axes[1].set_title("Precision-recall")
    _save(fig, "11_model_curves.png")

    explainer = shap.TreeExplainer(gbm)
    sample = lgb_test.sample(n=min(1500, len(lgb_test)), random_state=42)
    shap_values = explainer.shap_values(sample)
    if isinstance(shap_values, list):
        shap_values = shap_values[1]
    mean_abs = np.abs(shap_values).mean(axis=0)
    importance = (
        pd.DataFrame({"feature": sample.columns, "mean_abs_shap": mean_abs})
        .sort_values("mean_abs_shap", ascending=False)
    )
    importance.to_csv(TAB / "shap_importance.csv", index=False)

    plt.figure(figsize=(9, 7))
    shap.summary_plot(shap_values, sample, max_display=15, show=False)
    plt.title("What the model uses to flag food insecurity")
    plt.tight_layout()
    plt.savefig(FIG / "12_shap_summary.png", dpi=160, bbox_inches="tight")
    plt.close()

    fig, ax = plt.subplots(figsize=(8, 6))
    top = importance.head(12).sort_values("mean_abs_shap")
    ax.barh(top["feature"], top["mean_abs_shap"], color=PALETTE[0])
    ax.set_xlabel("Mean |SHAP|")
    ax.set_title("Top drivers of predicted food-insecurity risk")
    _save(fig, "13_shap_bar.png")

    metrics["top_shap"] = importance.head(12).to_dict(orient="records")
    gbm.booster_.save_model(str(MODEL_DIR / "fies_lightgbm.txt"))
    return metrics


def write_json(path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
