# Experiment 3: Social-class infographic, HIES 2024-25

**Script:** [`build_class_infographic.py`](build_class_infographic.py). It draws a one-page fact sheet in the style of the KIDE sheets (Ghani: [`2018 KIDE MAC.pdf`](../../2018%20KIDE%20MAC.pdf), [`2019 KIDE Urban Consumption.pdf`](../../2019%20KIDE%20Urban%20Consumption.pdf)): a bold headline, a note on definitions, four panels with italic text between them, and a data source line.

![Class infographic](outputs/class_infographic_2024_25.png)

**Classes** are the same as in [`../1_social_classes/HOW_CLASSES_ARE_DEFINED.pdf`](../1_social_classes/HOW_CLASSES_ARE_DEFINED.pdf): spending per person per day in 2023 PPP dollars, with lines at $3 / $6 / $10 / $20 ($1 = Rs 67.96 in 2024-25 prices). **Unit: the household.** Every share is % of households, weighted by the household weight. Population (240 million) appears only as the extrapolated total.

| Panel | What it shows |
|---|---|
| Number of households | Households in each class (million and %) |
| Consumption | Annual consumption of each class, $ billion (2023 PPP), and its share of the total |
| Main source of income | % of households in each class by their **largest source of cash income**: wages & salaries, own business, farming & livestock, remittances, or pension / BISP / other transfers / rent and profit |
| Durable ownership | % of households in each class owning at least one, as a shaded table: items in rows, classes in columns, darker shading = more households own it. Section 7 items, plus two digital ones: **Smartphone & internet** (a member owns a smartphone, Section 2C) and **Laptop or computer** (the household has a laptop or desktop, Section 5M1 `s5m1q115a`/`s5m1q116a`) |

**Why smartphone and internet are one row.** Section 5M1 also asks whether the household has internet (`s5m1q111a`). Those households are almost exactly the ones with a smartphone (99.9% weighted agreement), because home internet is mostly mobile data. Two rows would repeat the same numbers.

**Colours.** Classes run from orange (Lower) through grey (Middle) to blue (Upper), so each class has its own colour and the order from poorer to richer still shows. The durables table is shaded in one teal (darker = more households own it). Income sources use two greys plus violet, green and gold, none of which is used for a class. All sets were checked for colour-blind safety.

**How the main income source is found.** Section 1B earnings (main job, second job, other work) are assigned to wages, business or farming by the worker's employment status (`s1bq02`, `s1bq91`). Pensions (`s1bq13`), remittances and other transfers (Section 8A), and rent and profit (9A/9B) are added. The largest of the five decides the household's main source. The Section 1B parts add up exactly to `income_cash_month` in the household master file. Income in kind is left out, because a household does not live on it as a "source". 0.2% of households have no cash income; they are counted with "Pension, BISP & other".

## Files

| File | What it is |
|---|---|
| `build_class_infographic.py` | Computes every number and draws the page |
| `outputs/class_infographic_2024_25.pdf` / `.png` | The infographic (A4) |
| `outputs/class_infographic_2024_25_data.csv` | All the numbers on the page, one row per class plus all households |

## Re-running

From this folder: `python build_class_infographic.py`. It needs `../0_household_master/outputs/household_master.csv` and `../../HIES 2024_2025/Stata data/sec_1b_emp_income.dta`. The PPP and CPI constants are copied from `../reports/build_reports.py`; change them in both places.
