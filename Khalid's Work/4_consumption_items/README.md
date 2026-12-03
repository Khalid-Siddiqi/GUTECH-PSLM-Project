# Experiment 4: Meat consumption by class, and classes and meat by province and division (HIES 2024-25)

**Script:** [`consumption_items_geography.py`](consumption_items_geography.py). Run from this folder: `python consumption_items_geography.py` (about 1 minute). It reads the household master file, Section 6A, and the PBS coding scheme, and it takes the PPP rate and the 14-day recall factor from the [`hiespk`](../../hiespk/) package.

**Unit: the household**, weighted by the household weight. Per-person quantities are the household-weighted average of (household quantity ÷ household size). Classes are the same as in Experiments 1 and 3: spending per person per day in 2023 PPP dollars, with lines at $3 / $6 / $10 / $20. **Every estimate has a 95% confidence interval** that takes the survey design into account (strata and PSUs), because some divisions have small samples.

## 1. Meat by class

![Meat by class](charts/meat_by_class.png)

| | Lower | Lower-middle | Middle | Upper-middle | Upper | All |
|---|---:|---:|---:|---:|---:|---:|
| Ate meat in the last 14 days (% of households) | 68 | 83 | 91 | 94 | 95 | 85 |
| Ate beef / mutton (%) | 9 / 2 | 22 / 5 | 35 / 11 | 45 / 23 | 50 / 47 | 28 / 10 |
| Ate chicken / fish (%) | 62 / 11 | 74 / 12 | 82 / 16 | 86 / 22 | 89 / 32 | 77 / 15 |
| Meat and fish, kg per person per month | 0.23 | 0.43 | 0.79 | 1.30 | 2.18 | 0.69 |
| ... of which bought (not own or gifted) | 0.20 | 0.38 | 0.69 | 1.15 | 2.02 | 0.62 |
| Eggs per person per month | 1.1 | 2.2 | 4.0 | 6.1 | 9.1 | 3.4 |
| Spending on meat and fish, $ per household per month (2023 PPP) | 17.0 | 30.3 | 49.7 | 73.3 | 124.4 | 43.7 |
| Meat and fish, % of food spending | 5.8 | 7.7 | 9.8 | 11.8 | 13.0 | 9.4 |

- **An upper-class person eats about 9 times as much meat as a lower-class person** (2.18 vs 0.23 kg a month).
- **Chicken is the everyday meat of every class.** Even 62% of lower-class households ate it in the last two weeks.
- **Mutton is the clearest class marker:** 2% of lower-class households ate it in the last two weeks, against 47% of upper-class ones.
- Urban households eat more meat than rural ones (0.84 vs 0.59 kg per person per month).

## 2. Provinces

![Classes by province](charts/classes_by_province.png)

| | Punjab | Sindh | KP | Balochistan | Islamabad | Pakistan |
|---|---:|---:|---:|---:|---:|---:|
| Sample households | 13,271 | 8,327 | 5,607 | 2,706 | 212 | 30,123 |
| % upper-middle or upper ($10+ a day) | 20 | 19 | 11 | 8 | 46 | 18 |
| % lower (< $3 a day) | 9 | 17 | 11 | 15 | 3 | 12 |
| Meat and fish, kg per person per month | 0.63 | 0.82 | 0.66 | 0.81 | 1.01 | 0.69 |

- Punjab and Sindh have similar shares of better-off households, but **Sindh has almost twice Punjab's share of lower-class households** (17% vs 9%).
- **Sindh and Balochistan eat more meat** than Punjab and KP, at every class level. This looks like a dietary pattern, not only an income effect.

## 3. Divisions

![Divisions](charts/divisions.png)

**Yes, a division breakdown is possible.** The first two digits of the PSU code (`prcode`) identify the administrative division for every household, urban and rural. This was checked against the PBS coding scheme ([`Coding-Scheme-HIES-2024-25-RUralUrban.xlsx`](../../HIES%202024_2025/Coding-Scheme-HIES-2024-25-RUralUrban.xlsx)). All **31 divisions** of the four provinces and Islamabad are in the data; the 6 divisions of AJK and Gilgit-Baltistan are not in the public data. Division is now a standard concept in `hiespk` (`geo.division`).

**Read divisions with care.** HIES is designed to give reliable figures for provinces and for urban and rural areas, not for divisions. Samples range from 98 households in 7 PSUs (Mekran) to 2,214 households (Hyderabad). Seven divisions have fewer than 300 households or 25 PSUs, and are shown with hollow dots: Mekran, Rakhshan, Loralai, Zhob, Sibi, Bannu and Islamabad. Islamabad's share of upper-middle or upper households, for example, is 46% with a 95% interval of 28–64%.

- **Karachi (33%), Rawalpindi (32%) and Lahore (30%)** have the largest shares of upper-middle and upper households.
- **Mirpur Khas is the clear outlier at the bottom:** 51% of its households are lower class, only 46% ate any meat in the last two weeks (85% nationally), and it eats 0.26 kg per person per month, the lowest of any division.

**One-page infographic:** [`charts/meat_by_division_infographic.pdf`](charts/meat_by_division_infographic.pdf) shows all 31 divisions ranked by meat and fish per person, split into chicken, beef, mutton and fish, with households, % who ate meat and rupees spent. Built by [`build_meat_division_infographic.py`](build_meat_division_infographic.py) from `tables/by_division.csv`. Bold totals are those whose 95% interval excludes the national average.

**Checked against the 2023 Census:**
- The 31 divisions and all 136 census districts match the HIES coding scheme name for name.
- HIES weighted households are 1.04 times the census for Pakistan, as expected from growth since 2023.
- They are within ±15% of the census in 28 of 31 divisions. Dera Ismail Khan, Kohat and Bannu are 17–30% below.
- This affects only household totals, not the per-person amounts or shares shown.
- Details: [`../0_household_master/districts_vs_census_2023.py`](../0_household_master/districts_vs_census_2023.py). The infographic reads its numbers from that script's output table.

**Districts are not possible for the whole population.** HIES codes districts only for **rural** households (127 districts, median 128 sample households, minimum 14); urban households carry only their division. District figures would cover rural areas only and would be very imprecise. PBS's district-level survey is PSLM-DLS, not HIES.

## Checks against the PBS report

| Check | PBS 2024-25 report | This analysis |
|---|---|---|
| Beef / mutton / chicken / fish, % of food spending (Table 3.7.A) | 2.62 / 1.80 / 4.24 / 0.83 | 2.59 / 1.78 / 4.19 / 0.79 |
| Chicken, kg per person per month (Table 3.7.C) | 0.34 | 0.36 |
| Mutton, kg per person per month | 0.05 | 0.05 |
| Eggs per person per month | 2.83 | 2.97 |
| Beef, kg per person per month | 0.11 | 0.13 (bought only: 0.10) |

For this check only, quantities are computed as PBS does: total quantity ÷ total people. The tables above use the household average. Spending shares use PBS's definition of food, which includes hotels and restaurants.

- **Spending shares match PBS** to within 0.05 percentage points.
- **Quantities match for mutton**, and are 3–7% higher for chicken and eggs.
- **Beef is 17% higher.** PBS's figure lies between our "all sources" and "bought only" figures, and its report does not say how it counts quantities. This is noted as an open difference.

## Notes

- **Units.** The `unit` field in the data is empty, but the female questionnaire (Section 6F, Part A) gives them: kilograms for meat and fish, number for eggs. The implied prices agree (beef about Rs 1,000, mutton Rs 2,000, chicken Rs 600 per kg; eggs Rs 30 each).
- **Recall.** Meat is asked for the last 14 days. "Ate in the last 14 days" is therefore a two-week measure; monthly amounts are the 14-day amounts × 2.17.
- **Eid-ul-Adha** (7 June 2025) fell inside the fieldwork. Households interviewed in the two weeks after it report sacrifice meat as own production or gifts. These are 3.7% of the sample, close to the 3.8% a 14-day window takes from a full year, so Eid is fairly represented in an annual average. The "bought only" row shows the totals without it.
- "Meat" in "ate meat" means beef, mutton, chicken or other poultry. "Meat and fish" quantities also include fish. Other poultry (27 households) is in the totals but not shown separately.

## Files

| File | What it is |
|---|---|
| `consumption_items_geography.py` | All calculations and charts |
| `tables/meat_by_class.csv` | Every measure by class, with 95% intervals |
| `tables/by_urban_rural.csv`, `tables/by_province.csv` | The same, by area and province, plus class shares |
| `tables/by_division.csv` | The same for the 31 divisions, with sample households, PSUs and a small-sample flag |
| `charts/meat_by_class.png`, `charts/classes_by_province.png`, `charts/divisions.png` | The three charts above |
| `build_meat_division_infographic.py`, `charts/meat_by_division_infographic.pdf/.png` | One-page A4 infographic of meat and fish in all 31 divisions |
| `build_division_class_table.py`, `charts/division_codes_population_classes.pdf` (2 pages; PNGs `…classes.png`, `…classes_page2.png`), `tables/division_codes_population_classes.csv` | Page 2 ranks the 31 divisions by per capita consumption. Page 1 is a table of every division, with province subtotals. Columns:<br>• code (first two digits of the household code)<br>• households and persons per household<br>• population (survey 2024-25 and Census 2023)<br>• per capita consumption ($ a day, 2023 PPP) = total consumption ÷ population<br>• total consumption ($ bn a year) = per capita × households × household size<br>• % of households in each class<br>The CSV also has the household-weighted mean of per-person spending (`pcc_day_household_mean`), about 14% higher. With that mean, the formula would overstate the total. |
