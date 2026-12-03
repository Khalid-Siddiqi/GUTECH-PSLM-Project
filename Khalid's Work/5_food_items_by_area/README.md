# Experiment 5: Food and daily items (Section 6F) in villages, small towns and big cities (HIES 2024-25)

**Script:** [`food_items_by_area.py`](food_items_by_area.py). Run from this folder: `python food_items_by_area.py` (about 1 minute). It takes the recall periods and the PPP rate from the [`hiespk`](../../hiespk/) package.

**Section 6F** is the household expenditure section of the **female questionnaire**. Part A covers food in the last 14 days (milk, meat, eggs, fruit, vegetables, sugar, cold drinks, bottled water). Part B covers the last month (wheat, rice, pulses, cooking fats, tea, household goods, personal care, and food eaten outside the home). Its answers are stored in `sec_6a_consum_exp.dta` under the same item codes. The questionnaire gives the units: kg, litres, grams, or number for eggs.

**Unit: the household**, weighted by the household weight. Per-person quantities are the household-weighted average of (household quantity ÷ household size). Every estimate has a design-based 95% confidence interval in the tables.

## Areas: what "big city" and "small city" mean here

HIES 2024-25 has **no city code**. Urban households are identified only by their **division**, and PBS's sample design has no separate city strata (report, section 1.5). Cities are therefore approximated through divisions, using **Pakistan's 10 largest cities**:

| Area | Definition | Sample households | % of urban households |
|---|---|---:|---:|
| **Rural** | all rural households | 19,163 | |
| **Smaller cities & towns** | urban households of the 21 divisions that contain none of the 10 largest cities | 3,559 | 26% |
| **Large cities** | urban households of the divisions of Faisalabad, Rawalpindi, Gujranwala, Peshawar, Multan, Hyderabad, Islamabad and Quetta | 4,063 | 36% |
| **Karachi & Lahore** | urban households of Karachi and Lahore divisions, which are almost entirely the two megacities | 3,338 | 38% |

**Limitation:** each division's urban part also includes its smaller towns. Gujranwala Division's urban households, for example, include Sialkot and Gujrat. The "large cities" group is therefore partly small-town, and **the true gap between big cities and small towns is, if anything, larger** than shown. Karachi is the cleanest case: its division is the city.

## 1. All households

![All households](charts/food_by_area_all.png)

| Per person per month (unless stated) | Rural | Smaller towns | Large cities | Karachi & Lahore |
|---|---:|---:|---:|---:|
| Wheat & flour, kg | 7.4 | 6.7 | 6.4 | 5.2 |
| Rice, kg | 0.89 | 1.17 | 0.79 | 1.01 |
| Pulses, kg | 0.26 | 0.24 | 0.25 | 0.34 |
| Sugar, kg | 1.42 | 1.28 | 1.24 | 0.98 |
| Fresh milk, litres | 6.8 | 6.8 | 7.1 | 6.6 |
| Packaged milk, litres | 0.05 | 0.06 | 0.09 | 0.28 |
| Meat (beef, mutton, chicken), kg | 0.52 | 0.63 | 0.72 | 0.78 |
| Eggs, number | 2.8 | 3.4 | 4.0 | 4.9 |
| Cold drinks, litres | 0.29 | 0.36 | 0.43 | 0.45 |
| **% of households using** vegetable ghee | 84 | 68 | 69 | 51 |
| **% of households using** cooking oil | 25 | 45 | 49 | 74 |
| **% of households buying** packaged milk | 3 | 4 | 5 | 10 |
| **% of households** eating out or buying takeaway (last month) | 67 | 81 | 87 | 88 |
| Eating out & takeaway, $ per household per month (2023 PPP) | 19.0 | 24.8 | 36.0 | 50.6 |
| Fresh fruit, $ per household per month (2023 PPP) | 15.5 | 18.9 | 20.8 | 22.5 |

As a **share of food spending**, wheat falls from 13.3% in rural areas to 7.7% in Karachi & Lahore. Eating out rises from 4.3% to 9.5%. All items, areas and measures (with confidence intervals) are in [`tables/items_by_area.csv`](tables/items_by_area.csv).

## 2. At the same income: middle-class households only

Urban households are richer, so part of every urban–rural gap is simply income. Comparing only **middle-class households** ($6–10 per person a day, 2023 PPP) holds income roughly constant:

![Middle class only](charts/food_by_area_middle_class.png)

| Middle class only | Rural | Smaller towns | Large cities | Karachi & Lahore |
|---|---:|---:|---:|---:|
| Wheat & flour, kg per person per month | 8.1 | 7.0 | 6.4 | 5.3 |
| Sugar, kg | 1.65 | 1.38 | 1.26 | 0.96 |
| Fresh milk, litres | 9.0 | 7.4 | 7.6 | 6.2 |
| % using vegetable ghee / cooking oil | 81 / 31 | 63 / 52 | 67 / 55 | 49 / 77 |
| Eating out, $ per household per month (2023 PPP) | 24.7 | 25.1 | 31.5 | 37.7 |
| **Meat, kg per person per month** | **0.70** | **0.67** | **0.67** | **0.68** |
| Eggs, number | 3.8 | 3.9 | 4.1 | 4.5 |

## What it shows

1. **City life changes the diet even at the same income.** At equal income, a household in Karachi or Lahore eats a third less wheat than a rural one (5.3 vs 8.1 kg per person), less sugar and less fresh milk. It also spends about 50% more on eating out. These are differences in way of life, not in money: physically heavier work and home-produced milk and wheat in villages, and convenience food in cities.
2. **The switch from vegetable ghee to cooking oil is the clearest urban marker.** 84% of rural households use vegetable ghee and only 25% use cooking oil. In Karachi and Lahore it is 51% and 74%. The gap is almost as large at the same income.
3. **Meat differences are an income effect.** Across all households, meat rises from 0.52 to 0.78 kg per person from villages to megacities. Among middle-class households it is the same everywhere (0.67–0.70 kg).
4. **Smaller towns sit between villages and big cities** on almost every item, and are usually closer to the villages. Big-city habits are concentrated in Karachi and Lahore.
5. **Packaged milk and bottled water are still niche.** 10% and 3% of Karachi & Lahore households use them, and far fewer elsewhere. Fresh milk, about 6.8 litres per person a month, is universal in every area.

## 3. All 16 items in one picture: rural vs urban, classes, cities

Script: [`build_food_infographics.py`](build_food_infographics.py). Every amount is **per person per month** (fruit, vegetables and eating out in 2023 PPP dollars per person), household-weighted.

- **[Rural vs urban infographic (A4 PDF)](charts/food_rural_urban_infographic.pdf):** every item ranked by how much more (or less) urban households consume, with the rural and urban amounts. Grey bars mean the 95% interval of the difference includes zero (tea, fresh milk).
- **[Class heatmap](charts/food_by_class_heatmap.png):** every item by class. Wheat barely changes (×1.3 from lower to upper class); fruit ×16, cold drinks ×22, eating out ×25 and packaged milk ×36. **Vegetable ghee is the only item the upper class uses less of** than the lower-middle class, because richer households switch to cooking oil (×13).
- **[City heatmap](charts/food_by_city_heatmap.png):** the urban parts of the 10 largest cities' divisions. Karachi stands out for cooking oil, packaged milk, bottled water and eating out, and uses the least vegetable ghee. Peshawar has the most packaged milk and vegetable ghee. Quetta has the least fresh milk (2.0 litres) and the most sugar. Multan (7.8 kg) and Quetta (7.1 kg) eat the most wheat; Karachi, Lahore and Hyderabad the least (about 5.2 kg). Islamabad (91 households, 8 PSUs) is indicative only.

- **[Urban consumer markets: the 12 largest urban divisions (A4 landscape)](charts/urban_divisions_infographic.pdf):** urban areas of the 12 divisions with the largest urban population (82% of urban Pakistan), built by [`build_urban_divisions_infographic.py`](build_urban_divisions_infographic.py).
  - **Ten bar charts,** with the same 12 cities in the same order in each:
    - 2 market-size charts: households, and spending per person;
    - 8 key items: wheat, cooking oil, ghee, fresh milk, meat, eggs, fruit, eating out.
  - **Each chart** has its values on the bars and a dashed line for the urban average. Divisions with small samples have lighter bars.
  - **Tables with all 16 items:**
    - `tables/urban_divisions_items.csv`, with confidence intervals and tests against the rest of urban Pakistan;
    - `tables/urban_divisions_market.csv`, with households, population, consumption and the class share.

- **[Pakistan's 12 largest divisions (A4)](charts/top12_divisions_infographic.pdf):** the 12 most populous divisions (71% of the population), urban and rural together, ranked by % of households in the middle and upper class (MAC: $6 or more per person a day). Built by [`build_top12_divisions_infographic.py`](build_top12_divisions_infographic.py).
  - **Table:** population (total, urban, rural), spending per person, % MAC and eating out.
  - **Durable goods:** % of households owning nine items, with the same definitions as Experiment 3.
  - **Data:** `tables/top12_divisions_profile.csv`, which includes the confidence interval for % MAC.

- **[Urban and rural table for the 12 largest divisions (A4)](charts/top12_divisions_urban_rural_tables.pdf):** one table, largest division first, with population (urban, rural) and spending per person (urban, rural) side by side to two decimals. Built by [`build_top12_urban_rural_tables.py`](build_top12_urban_rural_tables.py).
  - `tables/top12_divisions_urban_rural_one_table.csv` holds the table.
  - `tables/top12_divisions_urban_rural.csv` adds % MAC with confidence intervals.

- **[Div 10: urban areas of 10 large divisions (A4)](charts/div10_urban_table.pdf):** the 12 most populous divisions minus D.G. Khan and Malakand, urban areas only. Built by [`build_div10_urban_table.py`](build_div10_urban_table.py).
  - **Three shares of Pakistan:** 29.77% of the population, 43.85% of the MAC population (44.44% of MAC households) and 39.73% of total consumption.
  - **Table:** % MAC (households), PCC ($ a day) and TAC ($ billion a year).
  - **Data:** `tables/div10_urban_table.csv` and `tables/div10_urban_shares.csv`.

- **[Div 10 and Pak3 (A4, 2 pages)](charts/pak3_table.pdf):** built by [`build_pak3_table.py`](build_pak3_table.py).
  - **Page 1:** the three Div 10 shares of Pakistan and the 10 divisions' urban areas ranked by % MAC (with PCC and TAC). Data: `tables/div10_by_division.csv`.
  - **Page 2:** the Pak3 table (Div 10, other urban and rural, together equal to Pakistan), with rows Pop, %Pop, TAC, %TAC, PCC, %MAC, % of total MAC, Dur5 (five durables) and Eat. Data: `tables/pak3_table.csv`.
- **[Div 5 and Pak3 (A4, 2 pages)](charts/Pakistan_5_Major_Urban_Areas_2024-25.pdf):** the same two pages for **Div 5** (urban Karachi, Lahore, Gujranwala, Rawalpindi, Faisalabad).
  - **Build command:** `python build_pak3_table.py 5`.
  - **Page 1** adds comparison rows for Div 10, urban Pakistan and Pakistan.
  - **Data:** `tables/Pakistan_5_Major_Urban_Areas_2024-25.csv` and `tables/div5_by_division.csv`.
  - **Definitions:** see [`../ABBREVIATIONS.md`](../ABBREVIATIONS.md).

`food_data.py` holds the households, areas, classes, items and estimator shared by the scripts.

## Checks against PBS Table 3.7.C (per capita quantities, urban and rural)

For this check only, quantities are computed the PBS way (total quantity ÷ total people). The definitions follow PBS: sugar is desi and milled without gur, and pulses exclude whole gram.

| Item | Urban: PBS / ours | Rural: PBS / ours |
|---|---|---|
| Wheat & flour, kg | 5.76 / 5.91 | 7.12 / 7.08 |
| Rice, kg | 0.89 / 0.91 | 0.84 / 0.84 |
| Pulses, kg | 0.27 / 0.26 | 0.25 / 0.25 |
| Fresh milk, litres | 6.12 / 6.29 | 6.17 / 6.15 |
| Cooking oil, litres | 0.47 / 0.50 | 0.17 / 0.17 |
| Sugar, kg | 1.07 / 1.08 | 1.31 / 1.33 |
| Tea, grams | 79.5 / 86.0 | 82.7 / 84.5 |
| Eggs, number | 3.44 / 3.70 | 2.44 / 2.51 |

10 of 16 comparisons are within 3%. Urban tea (+8%), urban eggs (+7%) and urban cooking oil (+6%) are a little higher. The full table is in [`tables/check_vs_pbs_table_3_7_C.csv`](tables/check_vs_pbs_table_3_7_C.csv).

## Notes

- **Recall periods:** Part A items (milk, meat, eggs, fruit, sugar, cold drinks, bottled water) are reported for 14 days and multiplied by 2.17 to get monthly amounts; Part B items are already monthly.
- **Eating out & takeaway** covers codes 110001–110020: meals, snacks and drinks bought outside the home. Code 110021 (food eaten at other households' weddings and festivals) is left out.
- Fruit, vegetables and eating out are mixed-unit groups, so they are shown in money, not quantities. **Money is in 2023 PPP dollars** ($1 = Rs 67.96 in 2024-25 prices, the rate behind the class lines); the CSV tables also keep the rupee amounts for checking against PBS.
- Quantities include own produce, wages in kind and gifts. This matters most for milk and wheat in rural areas.
- The middle-class comparison holds income roughly constant, not household size, province or other factors. A regression would be the next step for a formal test.

## Files

| File | What it is |
|---|---|
| `food_items_by_area.py` | All calculations and charts |
| `tables/items_by_area.csv` | 16 items × 6 areas (the four areas, all urban, Pakistan): % consuming, quantity per person, $ (2023 PPP) and Rs per household, % of food spending, with 95% intervals |
| `tables/items_by_area_middle_class_only.csv` | The same for middle-class households only |
| `tables/check_vs_pbs_table_3_7_C.csv` | Check against PBS per capita quantities |
| `charts/food_by_area_all.png`, `charts/food_by_area_middle_class.png` | The two area charts above |
| `food_data.py` | Shared data loading, item definitions and the design-based estimator |
| `build_food_infographics.py` | The infographic and the two heatmaps |
| `tables/items_rural_urban.csv`, `tables/items_rural_urban_difference.csv` | Per person amounts and % consuming, rural / urban / Pakistan; urban − rural difference with 95% interval |
| `tables/items_by_class.csv`, `tables/items_by_city.csv` | The same by class and by city, with sample households and PSUs |
| `charts/food_rural_urban_infographic.pdf/.png`, `charts/food_by_class_heatmap.png`, `charts/food_by_city_heatmap.png` | Section 3 |
