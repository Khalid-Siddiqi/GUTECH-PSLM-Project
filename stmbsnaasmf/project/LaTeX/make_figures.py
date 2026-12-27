"""Redraw project results as presentation figures with larger labels."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[2]
TAB = ROOT / "project" / "outputs" / "tables"
FIG = Path(__file__).resolve().parent / "figures"
FIG.mkdir(exist_ok=True)

NAVY = "#1F4E79"
AMBER = "#C47B2B"
FOREST = "#2F6F4E"
WINE = "#8C3A4A"
INK = "#243040"
SHORT_Q = {
    "Q1 poorest": "Q1",
    "Q2": "Q2",
    "Q3": "Q3",
    "Q4": "Q4",
    "Q5 richest": "Q5",
}

plt.rcParams.update(
    {
        "font.size": 13,
        "axes.titlesize": 14,
        "axes.labelsize": 12,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 11,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#D5DEE7",
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
    }
)


def save(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=180, bbox_inches="tight")
    plt.close(fig)


def province() -> None:
    df = pd.read_csv(TAB / "fies_moderate_by_province.csv").sort_values("weighted_rate")
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ax.barh(df["province_name"], df["weighted_rate"] * 100, color=NAVY)
    ax.set_xlabel("Households with moderate or severe food insecurity (%)")
    ax.set_xlim(0, 32)
    for y, value in enumerate(df["weighted_rate"] * 100):
        ax.text(value + 0.4, y, f"{value:.1f}", va="center", fontsize=11)
    save(fig, "province.png")


def basket() -> None:
    hh = pd.read_parquet(TAB / "household_analysis.parquet")
    plot = hh[hh["fies_complete"].fillna(False)].copy()
    plot["group"] = plot["fies_moderate"].map({True: "Food insecure", False: "Other households"})
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    sns.kdeplot(
        data=plot,
        x="food_item_count",
        hue="group",
        fill=True,
        common_norm=False,
        palette={"Food insecure": AMBER, "Other households": FOREST},
        ax=ax,
    )
    ax.set_xlabel("Distinct food items in the last fortnight")
    ax.set_ylabel("Density")
    legend = ax.get_legend()
    if legend is not None:
        legend.set_title("")
    save(fig, "basket.png")


def digital() -> None:
    df = pd.read_csv(TAB / "digital_gender_gap.csv")
    order = [
        "Uses internet",
        "Used a phone",
        "Owns a phone",
        "Owns a smartphone",
        "Has bank or mobile-money account",
    ]
    labels = ["Uses internet", "Used a phone", "Owns a phone", "Owns a smartphone", "Has an account"]
    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    y = range(len(order))
    men = [df[(df["group"] == "Men 15+") & (df["indicator"] == item)]["rate"].iloc[0] * 100 for item in order]
    women = [df[(df["group"] == "Women 15+") & (df["indicator"] == item)]["rate"].iloc[0] * 100 for item in order]
    ax.barh([i + 0.18 for i in y], men, height=0.34, color=NAVY, label="Men 15+")
    ax.barh([i - 0.18 for i in y], women, height=0.34, color=AMBER, label="Women 15+")
    ax.set_yticks(list(y), labels)
    ax.set_xlabel("Weighted share (%)")
    ax.set_xlim(0, 110)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2)
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(FIG / "digital.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def online_account() -> None:
    df = pd.read_csv(TAB / "online_without_account.csv")
    df = df[df["region"].isin(["Rural", "Urban"])]
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    sns.barplot(
        data=df,
        x="region",
        y=df["rate"] * 100,
        hue="group",
        palette={"Men online": NAVY, "Women online": AMBER},
        ax=ax,
    )
    ax.set_xlabel("")
    ax.set_ylabel("Online adults with no account (%)")
    ax.set_ylim(0, 105)
    ax.legend(frameon=False, title="")
    save(fig, "online_account.png")


def fies_internet() -> None:
    df = pd.read_csv(TAB / "fies_by_region_internet.csv")
    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    sns.barplot(
        data=df,
        x="region_name",
        y=df["rate"] * 100,
        hue="access",
        palette={"At least one internet user": NAVY, "No internet user": AMBER},
        ax=ax,
    )
    ax.set_xlabel("")
    ax.set_ylabel("Moderate or severe food insecurity (%)")
    ax.set_ylim(0, 42)
    ax.legend(frameon=False, title="")
    save(fig, "fies_internet.png")


def joint() -> None:
    df = pd.read_csv(TAB / "joint_deprivation_profiles.csv")
    fig, ax = plt.subplots(figsize=(6.8, 4.4))
    ax.barh(df["profile"], df["weighted_share"] * 100, color=NAVY)
    ax.set_xlabel("Weighted share of households (%)")
    ax.set_xlim(0, 75)
    ax.invert_yaxis()
    save(fig, "joint.png")


def health() -> None:
    df = pd.read_csv(TAB / "health_information_seeking.csv")
    fig, axes = plt.subplots(1, 2, figsize=(8.2, 4.2), sharey=True)
    people = df[df["panel"].str.startswith("People")]
    homes = df[df["panel"].eq("Households")]
    axes[0].bar(people["group"], people["rate"] * 100, color=[NAVY, WINE])
    axes[1].bar(homes["group"], homes["rate"] * 100, color=[FOREST, AMBER])
    axes[0].set_title("Adults online")
    axes[1].set_title("Households")
    axes[0].set_ylabel("Sought health information (%)")
    axes[0].set_ylim(0, 24)
    save(fig, "health.png")


def gaps() -> None:
    df = pd.read_csv(TAB / "story_by_consumption_quintile.csv")
    labels = df["quintile"].map(SHORT_Q)
    fig, ax = plt.subplots(figsize=(7.2, 4.5))
    ax.plot(labels, df["internet_gap"] * 100, marker="o", color=NAVY, label="Internet use")
    ax.plot(labels, df["phone_ownership_gap"] * 100, marker="o", color=AMBER, label="Phone ownership")
    ax.plot(labels, df["account_gap"] * 100, marker="o", color=FOREST, label="Account ownership")
    ax.axhline(0, color="#888888", linewidth=1)
    ax.set_ylabel("Men minus women (percentage points)")
    ax.set_xlabel("")
    ax.legend(frameon=False)
    save(fig, "gaps.png")


def region() -> None:
    df = pd.read_csv(TAB / "story_by_quintile_region.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.4), sharey=True)
    for ax, name in zip(axes, ["Rural", "Urban"]):
        part = df[df["region"].eq(name)]
        labels = part["quintile"].map(SHORT_Q)
        ax.plot(labels, part["men_internet"] * 100, marker="o", color=NAVY, label="Men: internet")
        ax.plot(labels, part["women_internet"] * 100, marker="o", color=AMBER, label="Women: internet")
        ax.plot(labels, part["men_account"] * 100, marker="o", color=FOREST, label="Men: account")
        ax.plot(labels, part["women_account"] * 100, marker="o", color=WINE, label="Women: account")
        ax.set_title(name)
        ax.set_ylim(0, 100)
    axes[0].set_ylabel("Weighted share of adults (%)")
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(FIG / "region.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def ladder() -> None:
    df = pd.read_csv(TAB / "durable_ladder_by_quintile.csv")
    df = df[df["quintile"].ne("All")]
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    for item, part in df.groupby("item", sort=False):
        ax.plot(part["quintile"].map(SHORT_Q), part["rate"] * 100, marker="o", label=item)
    ax.set_ylabel("Households owning the item (%)")
    ax.set_ylim(0, 105)
    ax.legend(frameon=False, fontsize=8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    fig.tight_layout()
    fig.savefig(FIG / "ladder.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def engel() -> None:
    df = pd.read_csv(TAB / "engel_shares_by_quintile.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 4.3), sharex=True)
    df = df.assign(quintile=df["quintile"].map(SHORT_Q), share_pct=df["share"] * 100)
    left = df[df["category"].isin(["Food", "Essential food", "Fruit"])]
    right = df[df["category"].isin(["Transport", "Education", "Health"])]
    sns.lineplot(data=left, x="quintile", y="share_pct", hue="category", marker="o", ax=axes[0])
    sns.lineplot(data=right, x="quintile", y="share_pct", hue="category", marker="o", ax=axes[1])
    axes[0].set_ylabel("Share of annual consumption (%)")
    axes[1].set_ylabel("")
    for ax in axes:
        ax.set_xlabel("")
        ax.legend(frameon=False, title="")
    save(fig, "engel.png")


def retrieval() -> None:
    fig, ax = plt.subplots(figsize=(5.8, 4.2))
    ax.bar(["All households", "Retrieved neighbours"], [19.3, 41.5], color=["#4C4C4C", AMBER])
    ax.set_ylabel("Moderate or severe food insecurity (%)")
    ax.set_ylim(0, 52)
    save(fig, "retrieval.png")


def reasons() -> None:
    df = pd.read_csv(TAB / "reasons_no_internet.csv").sort_values("share_of_offline")
    fig, ax = plt.subplots(figsize=(7.0, 4.4))
    ax.barh(df["reason"], df["share_of_offline"] * 100, color=NAVY)
    ax.set_xlabel("Share of people offline who cited this reason (%)")
    save(fig, "reasons.png")


def shap() -> None:
    df = pd.read_csv(TAB / "shap_importance.csv").head(8).iloc[::-1]
    labels = {
        "rooms_per_person": "Rooms per person",
        "share_literate": "Adult literacy",
        "food_fruit": "Fruit items",
        "province_name_KP": "Living in KP",
        "hh_smartphone": "Household smartphone",
        "share_internet": "Internet share",
        "share_account": "Account share",
        "flush_toilet": "Flush toilet",
    }
    fig, ax = plt.subplots(figsize=(7.0, 4.2))
    ax.barh(df["feature"].map(labels), df["mean_abs_shap"], color=NAVY)
    ax.set_xlabel("Mean absolute SHAP value")
    save(fig, "shap.png")


def online_exclusion() -> None:
    df = pd.read_csv(TAB / "online_exclusion_by_quintile.csv")
    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    labels = df["quintile"].map(SHORT_Q)
    ax.plot(labels, df["women_online_no_account"] * 100, marker="o", color=NAVY, label="Online women, no account")
    ax.plot(labels, df["women_online_no_phone"] * 100, marker="o", color=AMBER, label="Online women, no own phone")
    ax.plot(labels, df["men_online_no_account"] * 100, marker="o", color=FOREST, label="Online men, no account")
    ax.set_ylabel("Share of adults already online (%)")
    ax.set_ylim(0, 105)
    ax.legend(frameon=False)
    save(fig, "online_exclusion.png")


def main() -> None:
    province()
    basket()
    digital()
    online_account()
    fies_internet()
    joint()
    health()
    gaps()
    region()
    ladder()
    engel()
    retrieval()
    reasons()
    shap()
    online_exclusion()
    print("Wrote presentation figures to", FIG)


if __name__ == "__main__":
    main()
