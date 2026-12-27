"""Create the submission notebook."""

from pathlib import Path

import nbformat as nbf

NB_PATH = Path(__file__).resolve().parent / "hies_food_digital_health.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text)


def code(text: str):
    return nbf.v4.new_code_cell(text)


def main() -> None:
    nb = nbf.v4.new_notebook()
    nb.cells = [
        md(
            """# The last connected person
## Food insecurity, digital access, and health information in Pakistan

**Course:** Foundations of Data Science  
**Data:** HIES 2024-25 Phase 1, cleaned microdata  
**Lifecycle:** Obtain → Scrub → Explore → Model → Interpret

This notebook is the reproducible companion to `project/report/data_story.md`.

### Research questions
1. Where is moderate or severe food insecurity concentrated, and how does the food basket change?
2. Who is left out of meaningful digital access: phones, internet use, and accounts?
3. Do those gaps also appear in online health-information seeking and child care?
4. As consumption rises, do phone and account gaps close, and does the durable ladder still hold?
5. Can we predict at-risk households, explain the prediction, and retrieve similar households?

### Building blocks
- **Big data:** 2.25 million cleaned consumption item rows
- **Social network analysis:** within-household kinship graphs only; families are not linked to each other
- **Information retrieval:** food baskets as documents, nearest-neighbour retrieval
- **Machine learning:** logistic regression and LightGBM
- **Explainability:** SHAP

NLP is not used. The survey is coded, not free text.
"""
        ),
        md("## 0. Setup"),
        code(
            """from pathlib import Path
import json
import sys

import pandas as pd
from IPython.display import Image, Markdown, display

HERE = Path.cwd()
# Allow running from the dataset root or from project/notebooks.
candidates = [HERE, HERE.parent, HERE.parent.parent]
ROOT = next(p for p in candidates if (p / "outputs" / "cleaned").exists())
PROJECT = ROOT / "project"
sys.path.insert(0, str(PROJECT))

FIG = PROJECT / "outputs" / "figures"
TAB = PROJECT / "outputs" / "tables"
METRICS = PROJECT / "outputs" / "metrics.json"
print("Dataset root:", ROOT)
"""
        ),
        md(
            """## 1. Obtain

The QC report already confirmed 26 source files, 30,123 households, and weights that reproduce about 40.1 million households. This project reads the cleaned parquet files. It does not modify the original Stata files.
"""
        ),
        code(
            """clean = ROOT / "outputs" / "cleaned"
files = [
    "plist_roster.parquet",
    "sec_05m4_fies.parquet",
    "sec_02c_ict.parquet",
    "sec_05m1_housingchar.parquet",
    "sec_05m2_watersanitation.parquet",
    "sec_2ab_education.parquet",
    "sec_1b_emp_income.parquet",
    "Sec_04e_decisionmaking.parquet",
    "Sec_03a_diarrhoea.parquet",
    "sec_03c_malaria.parquet",
    "sec_6a_consum_exp.parquet",
    "weight.parquet",
]
rows = []
for name in files:
    frame = pd.read_parquet(clean / name)
    rows.append({"file": name, "rows": len(frame), "columns": frame.shape[1]})
pd.DataFrame(rows)
"""
        ),
        md(
            """## 2. Scrub and feature construction

Phase 1 already fixed keys, labels, FIES sentinel codes, and item-total rows. The analysis layer then:

- scores FIES only on complete eight-item households
- compares ICT for adults 15+
- builds kinship edges only when the relative is in the same household
- uses the food-item list for basket diversity
- annualises Section 6 with the 2024-25 recall periods and ranks households by monthly consumption per person
- keeps survey weights for descriptive rates

The next cell runs the full pipeline: features, figures, retrieval, models, and SHAP. It takes about half a minute.
"""
        ),
        code(
            """from src.run_pipeline import main

main()
metrics = json.loads(METRICS.read_text(encoding="utf-8"))
metrics["meta"]
"""
        ),
        md(
            """## 3. Explore

National shares below are weighted. Moderate or severe food insecurity means a raw FIES score of 4 or higher. This is not the FAO Rasch SDG rate.
"""
        ),
        code(
            """explore = metrics["explore"]
headline = pd.Series({
    "Moderate or severe FIES": explore["weighted_fies_moderate"],
    "Severe FIES": explore["weighted_fies_severe"],
    "Households with no internet user": explore["weighted_hh_disconnected"],
    "FIES if household has an internet user": explore["fies_mod_if_any_internet"],
    "FIES if household has no internet user": explore["fies_mod_if_disconnected"],
    "Food insecure and offline": explore["weighted_joint_risk"],
    "Men 15+ with an account": explore["adult_account_male"],
    "Women 15+ with an account": explore["adult_account_female"],
}).map(lambda x: f"{x:.1%}")
headline.to_frame("weighted rate")
"""
        ),
        code(
            """display(pd.read_csv(TAB / "fies_moderate_by_province.csv"))
display(Image(filename=str(FIG / "01_fies_by_province.png")))
display(Image(filename=str(FIG / "05_food_diversity.png")))
"""
        ),
        md(
            """**Story beat.** The national rate is 18.4%. Balochistan is 27.2% and KP is 12.2%. Food-insecure households also record a narrower fortnightly food basket.
"""
        ),
        code(
            """display(pd.read_csv(TAB / "digital_gender_gap_ci.csv"))
display(Image(filename=str(FIG / "03_digital_gender_gap.png")))
display(pd.read_csv(TAB / "digital_gender_by_region.csv"))
display(Image(filename=str(FIG / "03b_digital_gender_by_region.png")))
display(pd.read_csv(TAB / "online_without_account.csv"))
display(Image(filename=str(FIG / "03c_online_without_account.png")))
display(pd.read_csv(TAB / "fies_by_region_internet.csv"))
display(Image(filename=str(FIG / "02_fies_by_internet_region.png")))
display(pd.read_csv(TAB / "reasons_no_internet.csv"))
display(Image(filename=str(FIG / "06_reasons_offline.png")))
"""
        ),
        md(
            """**Story beat.** These are weighted answers to survey questions, not model outputs. Adult internet use is almost the same for men and women, including inside rural and urban areas. Phone use is also high for both. Phone ownership is not: 81.2% of men versus 36.7% of women. The account question is about a bank or mobile-money account, not a social-media account. Account ownership is 49.6% versus 8.3%. Among women who already use the internet, 88.1% still have no such account.
"""
        ),
        code(
            """display(pd.read_csv(TAB / "health_information_seeking.csv"))
display(Image(filename=str(FIG / "04_health_information.png")))
print("Child diarrhoea, household share:", f"{explore['hh_child_diarrhoea']:.1%}")
print("Consulted someone:", f"{explore['diarrhoea_consulted']:.1%}")
print("Gave ORS:", f"{explore['diarrhoea_ors']:.1%}")
print("Consulted, household online:", f"{explore['diarrhoea_consulted_online']:.1%}")
print("Consulted, household offline:", f"{explore['diarrhoea_consulted_offline']:.1%}")
print("Malaria or dengue, household share:", f"{explore['hh_malaria_or_dengue']:.1%}")
"""
        ),
        md(
            """**Story beat.** Online health-information seeking is uncommon, lower for women, and lower in food-insecure households. Child diarrhoea consultation is already common and only slightly lower when the household is offline. Digital health is an unequal extra channel, not yet the main path to care.
"""
        ),
        md(
            """## 4. Consumption ranks, durables, and the gaps that money does not close

Households are ranked by reconstructed monthly consumption per person. Each quintile holds about 20% of the weighted population. This is a relative rank inside HIES 2024-25. It is not Ghani's $2 to $10 PPP middle class.
"""
        ),
        code(
            """living = metrics["living"]
pd.Series({
    "Monthly consumption per household": living["weighted_monthly_hh_consumption"],
    "Published HIES monthly consumption per household": living["pbs_monthly_hh_consumption"],
    "Monthly consumption per person": living["weighted_monthly_pc_consumption"],
    "Published HIES monthly consumption per person": living["pbs_monthly_pc_consumption"],
}).to_frame("rupees")
"""
        ),
        code(
            """display(pd.read_csv(TAB / "consumption_quintile_bounds.csv"))
display(pd.read_csv(TAB / "durable_ladder_by_quintile.csv"))
display(Image(filename=str(FIG / "14_durable_ladder.png")))
display(pd.read_csv(TAB / "engel_shares_by_quintile.csv"))
display(Image(filename=str(FIG / "15_engel_shares.png")))
display(pd.read_csv(TAB / "story_by_consumption_quintile.csv"))
display(Image(filename=str(FIG / "16b_digital_levels_by_quintile.png")))
display(Image(filename=str(FIG / "16_gaps_by_quintile.png")))
display(Image(filename=str(FIG / "17_fies_internet_by_quintile.png")))
display(pd.read_csv(TAB / "ghani_profile_by_quintile_region.csv"))
display(pd.read_csv(TAB / "story_by_quintile_region.csv"))
display(Image(filename=str(FIG / "18_internet_account_by_region_quintile.png")))
display(pd.read_csv(TAB / "online_exclusion_by_quintile.csv"))
display(Image(filename=str(FIG / "19_online_exclusion_by_quintile.png")))
display(pd.read_csv(TAB / "q5_digital_by_status.csv"))
display(pd.read_csv(TAB / "connected_households_by_quintile.csv"))
display(pd.read_csv(TAB / "offline_reasons_by_quintile_sex.csv"))
"""
        ),
        md(
            """**Story beat.** Internet-use parity means adult men and women report using the internet at similar rates. That can look as if the gender gap has closed. It does not say who owns the phone or who has a bank or mobile-money account. Across consumption ranks, internet use converges. Women's phone ownership rises but stays behind men's. Women's accounts barely rise, while men's accounts climb sharply, so the account gap widens in richer households. The closer cuts keep that result: the account gap widens in both rural and urban areas, most online women in Q5 still have no account, and college education raises women's accounts without matching men's. The 2011 durable order has also moved: motorcycles and household smartphones now appear early. Sewing machines rise and then level off. Computers, air conditioners, and cars remain top-quintile goods.
"""
        ),
        md(
            """## 5. Social network analysis

Each household is a graph. People are nodes. Spouse and parent links inside the roster are edges. A household with exactly one adult internet user is treated as having an information broker.
"""
        ),
        code(
            """sna = metrics["sna"]
pd.Series({
    "Mean kinship density": sna["mean_kin_density"],
    "Mean isolate share": sna["mean_isolate_share"],
    "FIES, three-generation household": sna["fies_mod_three_gen"],
    "FIES, not three-generation": sna["fies_mod_not_three_gen"],
    "FIES, information-broker household": sna["fies_mod_broker"],
    "FIES, other households": sna["fies_mod_no_broker"],
    "Share of households with one adult broker": explore["broker_share"],
}).to_frame("value")
"""
        ),
        code(
            """display(Image(filename=str(FIG / "08_network_food_insecure_broker.png")))
display(Image(filename=str(FIG / "08_network_food_secure_connected.png")))
display(Image(filename=str(FIG / "09_kinship_density.png")))
display(pd.read_csv(TAB / "joint_deprivation_profiles.csv"))
display(Image(filename=str(FIG / "07_joint_profiles.png")))
"""
        ),
        md(
            """**Story beat.** Three-generation households are not the hungrier households in this file. Broker households are slightly hungrier, and the example graph shows why a household-level "connected" flag is too coarse: one teenager can be the only person online.
"""
        ),
        md(
            """## 6. Information retrieval

The consumption file is the big-data block. After aggregation, each household is a document whose terms are the food items it consumed. A query asks for the nearest households to a rural, offline, food-insecure basket.
"""
        ),
        code(
            """retrieval = metrics["retrieval"]
pd.Series({
    "Queries": retrieval["n_queries"],
    "Base moderate/severe rate": retrieval["base_moderate_rate"],
    "Precision@10 for food insecurity": retrieval["mean_precision_at_10_fies"],
    "Lift": retrieval["lift_fies"],
    "Precision@10 for offline household": retrieval["mean_precision_at_10_offline"],
    "Food-item vocabulary": retrieval["vocab_size"],
}).to_frame("value")
"""
        ),
        code(
            """display(Image(filename=str(FIG / "10_retrieval_lift.png")))
display(pd.read_csv(TAB / "retrieval_example_neighbors.csv"))
"""
        ),
        md(
            """**Story beat.** Nearest food baskets are food-insecure about twice as often as a random household. Retrieval is a way to find look-alike households, not a substitute for the FIES interview.
"""
        ),
        md(
            """## 7. Model and explainability

The target is moderate or severe food insecurity. The eight FIES answers are excluded from the features. The split keeps whole PSUs together.
"""
        ),
        code(
            """model = metrics["model"]
pd.Series({
    "Train households": model["n_train"],
    "Test households": model["n_test"],
    "Train PSUs": model["n_train_psu"],
    "Test PSUs": model["n_test_psu"],
    "Test positive rate": model["positive_rate_test"],
    "Logistic ROC-AUC": model["logit_roc_auc"],
    "Logistic PR-AUC": model["logit_pr_auc"],
    "LightGBM ROC-AUC": model["gbm_roc_auc"],
    "LightGBM PR-AUC": model["gbm_pr_auc"],
    "LightGBM recall, food-insecure class": model["gbm_report"]["1"]["recall"],
    "LightGBM precision, food-insecure class": model["gbm_report"]["1"]["precision"],
}).to_frame("value")
"""
        ),
        code(
            """display(Image(filename=str(FIG / "11_model_curves.png")))
display(pd.read_csv(TAB / "shap_importance.csv").head(12))
display(Image(filename=str(FIG / "13_shap_bar.png")))
display(Image(filename=str(FIG / "12_shap_summary.png")))
"""
        ),
        md(
            """**Story beat.** LightGBM ranks households better than a coin toss and better than the base rate. SHAP points to crowding, literacy, smartphone ownership, and the food basket. Those are screening signals. They are not proof that buying a phone ends hunger.
"""
        ),
        md(
            """## 8. Interpret

- Food programmes should look past the national average. Province matters, and so does whether anyone in the household is online.
- Telecom success is not "women now use the internet at the same rate as men". The account gap is wider in the richest consumption quintile than in the poorest, in both rural and urban areas.
- Most women already online in the richest fifth still have no bank or mobile-money account.
- Account ownership and the single household broker are the remaining gaps.
- Health programmes can use digital channels, but women and food-insecure households currently use online health information less. Clinic care-seeking for child diarrhoea is already relatively high.

### Limitations
- Cross-section: association, not causation.
- Raw FIES scores, not FAO Rasch prevalence.
- Descriptive rates are weighted; the classifier is not.
- The train-test split keeps PSUs intact, but it is still one split.
- Confidence intervals are Kish approximations, not full survey-design variances.
- Account means a bank or mobile-money account, not a social-media account.
- The consumption rank is a documented reconstruction, close to the published HIES averages, and not a PPP middle-class class.
- Household graphs use only relatives who live in the roster.

The written story is in `project/report/data_story.md`.
"""
        ),
    ]
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    NB_PATH.write_text(nbf.writes(nb), encoding="utf-8")
    print("Wrote", NB_PATH)


if __name__ == "__main__":
    main()
