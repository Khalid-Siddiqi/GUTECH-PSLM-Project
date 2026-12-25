# Experiment 6: Household assets (wealth) by social class, HIES 2024-25

**Script:** [`build_asset_profile.py`](build_asset_profile.py). Run it from this folder with `python build_asset_profile.py` (about 1 minute). The asset values are built in [`asset_data.py`](asset_data.py).

**Output:** [`charts/asset_profile_2024_25.pdf`](charts/asset_profile_2024_25.pdf), one A4 landscape page. It is **Table 9 ("Household Asset Profile") of Ghani (2014), p. 29**, redone for 2024-25 ([PDF](../../Reading%20Material/Emerging%20Middle%20Class%20in%20Pakistan%20How%20it%20consumes%20,%20earns%20and%20saves.pdf)). It gives the share of total household asset value in each asset type (A1–A6) for All Pk / Urban / Rural, the 5 classes, and the 5 classes within urban and within rural areas. The CSV tables also keep mean and median assets per household, ownership rates, a reported-values-only version, and Ghani's 2010-11 numbers beside 2024-25.

![Table 9, 2024-25](charts/asset_profile_2024_25.png)

**Unit: the household.** Every figure is weighted by the household weight. A share is an aggregate share: Σ (weight × asset value) ÷ Σ (weight × total assets) for the households in the column. **Classes** are the same as in Experiment 3: consumption per person per day in 2023 PPP dollars, with lines at $3 / $6 / $10 / $20. **Money** is in 2023 PPP dollars ($1 = Rs 67.96).

## The six assets and where they come from

| Asset | Definition (Ghani) | HIES 2024-25 source |
|---|---|---|
| A1 Agricultural land | expected sale value of agricultural land owned | 9A code 901, Q6 ("if you want to sell…"), **plus farm-sheet land** (see below) |
| A2 Residence | completed or under-construction residential buildings owned | 9A code 903, Q6, **plus owner-occupied homes with no value** (see below) |
| A3 Other property | non-agricultural land and commercial buildings | 9A codes 902 + 904, Q6 |
| A4 Animals | sale value of animals owned now | 10B column A, codes 151–160 (cattle, buffalo, camel, sheep, goat, horses, asses, mules, poultry, other) |
| A5 Durables | market value of durables owned | Section 7 number owned now × **resale price** (see below) |
| A6 Savings & jewellery | all savings and jewellery | 9B codes 951 (net savings) + 955 (gold, silver, jewellery) + 958 (shares, securities) |
| *Loans (liability)* | | 9B code 963, loans currently owed; shown separately, not subtracted |

## Three gaps in the 2024-25 questionnaire, and how they are handled

1. **Durables have no value.** In 2024-25, Section 7 records only how many of each of 35 items the household owns, plus the amount received if one was sold. Each item is valued at its **median resale price in the survey**: amount received ÷ number sold. Examples: car Rs 825,000, tractor Rs 1.4 m, motorcycle Rs 45,000, fridge Rs 40,000, AC Rs 85,000. Three items with fewer than 10 sales are priced as a similar item (scooter as motorcycle, knitting machine as sewing machine, motor boat as van). See [`tables/durable_resale_prices.csv`](tables/durable_resale_prices.csv). Second-hand prices are probably lower than what owners would say their items are worth, so **A5 is a lower bound**. Mobile phones and computers are not in Section 7 and are not counted.
2. **Farm land on the agricultural sheet.** Section 9A tells the enumerator not to repeat land already reported on the agricultural sheet (10A), and 10A records acres but no value. 1,978 households own more acres in 10A than they list in 9A. The extra acres are valued at the median 9A price per acre in the same district (else division, else province). This fill is **34% of A1**.
3. **Owner-occupied homes with no value.** 4,570 households are owner-occupiers in Section 5M1 but report no residential building in 9A (mostly answering "no" to 9A Q1). Each gets the median 9A home value of reporting owner-occupiers of the same class, in the same division and area (urban or rural). This fill is **15% of A2**.

Together the two fills are 19% of all assets. [`tables/asset_profile_table9_reported_only.csv`](tables/asset_profile_table9_reported_only.csv) gives the same table without them.

**Corrections to reported values.**
- In 9A, 1,264 households say their residence is "not owned now" (Q2) but still give its sale value. 1,172 of them are owner-occupiers in 5M1, so the value is kept unless the property was sold during the year.
- One jewellery value of Rs 440,000,308, from a household spending $13 a day per person, is read as Rs 440,000.

## Results (complete version, % of total assets)

| | All Pk | Urban | Rural | Lower | Lower-middle | Middle | Upper-middle | Upper |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A1 Agricultural land | 34.8 | 13.3 | 50.8 | 26.4 | 32.1 | 36.3 | 37.7 | 33.3 |
| A2 Residence | 50.3 | 69.8 | 35.8 | 56.2 | 53.0 | 49.7 | 47.3 | 51.1 |
| A3 Other property | 5.5 | 8.6 | 3.2 | 5.7 | 3.8 | 4.6 | 5.8 | 8.8 |
| A4 Animals | 2.3 | 0.6 | 3.6 | 5.4 | 4.0 | 2.5 | 1.5 | 0.6 |
| A5 Durables | 3.5 | 4.1 | 3.2 | 3.7 | 3.8 | 3.5 | 3.7 | 3.1 |
| A6 Savings & jewellery | 3.5 | 3.7 | 3.4 | 2.6 | 3.3 | 3.6 | 4.1 | 3.1 |
| **Mean assets per household ($ thousand)** | 96.9 | 101.8 | 93.5 | 24.9 | 52.8 | 105.4 | 177.9 | 450.9 |
| **Median assets per household ($ thousand)** | 39.2 | 52.8 | 33.0 | 13.5 | 29.9 | 59.7 | 100.8 | 214.0 |

- **Land and the home are 85% of household wealth.** In urban areas the home dominates (70%). In rural areas agricultural land is now slightly larger than the home (51% vs 36%; 42% vs 41% on reported values only).
- **Wealth rises steeply with class.** An Upper-class household holds about 18 times the assets of a Lower-class one on average (median: 16 times). Its consumption per person is about 15 times as high.
- **Poorer households hold more of their wealth in animals.** Animals are 5.4% of a Lower-class household's assets and 0.6% of an Upper-class one's. The share holding savings or jewellery rises from 24% (Lower) to 53% (Upper). The share owing loans falls from 18–20% (Lower, Lower-middle) to 5% (Upper).
- **Against Ghani's 2010-11 table** (`tables/ghani_2010_11_vs_2024_25.csv`, reported values, his class lines):
  - Agricultural land rose from 5.0% to 28.5% of assets, and animals fell from 8.3% to 2.9%.
  - Durables fell from 14.4% to 4.4%. This drop is **not like for like**: PSLM 2010-11 asked for a value, while 2024-25 uses resale prices.
  - Savings and jewellery fell from 10.7% to 4.4%.
  - Ghani does not say whether he weighted by households or by population, so his numbers may not be in the same unit.

**Fragile cells.**
- Upper class in rural areas has 298 sample households (marked \*).
- Urban Lower class, A3 (21%): five households with Rs 25–35 m of commercial property make up 57% of that cell.
- The 10 wealthiest households hold 5.4% of all weighted assets, so means move with a few large holdings. The medians in `tables/asset_profile_table9.csv` are the steadier measure.

## Files

| File | What it is |
|---|---|
| `asset_data.py` | Builds one row per household with A1–A6 in rupees (complete and reported-only), loans and the fills |
| `build_asset_profile.py` | Computes the tables and draws the page |
| `charts/asset_profile_2024_25.pdf` / `.png` | The table (one page) |
| `tables/asset_profile_table9.csv` | The table (all 18 columns), plus mean/median assets, loans, households, sample size |
| `tables/asset_profile_table9_reported_only.csv` | Same table without the farm-land and home fills |
| `tables/asset_values_by_class.csv` | Mean value per household, % owning, and median among owners, by class |
| `tables/ghani_2010_11_vs_2024_25.csv` | Ghani's Table 9 and 2024-25 in his classes (reported-only and complete) |
| `tables/durable_resale_prices.csv` | Resale price used for each Section 7 item, number of sales, share of durable value |
| `tables/household_assets.csv` | One row per household (30,123): class, weight, each asset in rupees, fills, loans |

Needs `../0_household_master/outputs/household_master.csv`, the Stata files in `../../HIES 2024_2025/Stata data/` (sections 5M1, 7, 9A, 9B, 10A, 10B), and the `hiespk` package for the PPP rate.
