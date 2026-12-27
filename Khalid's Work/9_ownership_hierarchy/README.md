# Experiment 9: the hierarchy of durable goods ownership

**Paper:** [`paper/main.pdf`](paper/main.pdf), *The Hierarchy of Durable Goods Ownership in Pakistan: A Mokken Scale Analysis of HIES 2024-25*, by Khalid Khurshid Siddiqui (sole author).
- Format: ICLBM proceedings style like the GCMIB paper (IEEE two-column conference layout, numbered references), 7 pages. The single-column journal version (author-year references) is kept as `paper/main_journal.tex` / `main_journal.pdf`.
- 28 references, each checked against Crossref or the issuing body.
- Possible journals: *Journal of Consumer Behaviour*, *International Journal of Consumer Studies*, *Journal of Consumer Marketing*. For a journal, start from `main_journal.tex`.

**Unit:** the household. Every share and every scaling coefficient is weighted by the household weight. **Money:** 2023 PPP dollars, $1 = Rs 67.96.

## Question

Do Pakistani households own durable goods in a cumulative order, a ladder in which owning a rarer good implies owning the commoner ones? Does the same order hold everywhere? Which goods break the order, and why?

## Data and method

- **Data:** HIES 2024-25, 30,123 households.
- **Goods:** every Section 7 durable owned by 1.5%–90% of households, plus a smartphone and a laptop or computer: **32 goods**. Dropped: fan (93.7%), generator, van/truck/bus and motor boat.
- **Scale analysis:** weighted Mokken scale analysis, using the automated item selection procedure at c = 0.3, with c = 0.4 as a sensitivity check.
- **Standard errors:** a bootstrap of PSUs within strata (200 replicates).
- **Checks:** monotonicity (rest-score groups), invariant item ordering (pairwise rest-score checks and H^T), and the order within subgroups (urban/rural, province, segment).
- **Index comparison:** the scale count against a count of all 32 goods and against a principal-components asset index (Filmer and Pritchett), each compared with consumption per person.

## Main results

- **One strong scale of 20 goods**, H = 0.52 (SE 0.004). It runs:
  - from an iron, a smartphone and a washing machine;
  - through a chair, motorcycle, table, refrigerator and LCD television;
  - to an air conditioner, laptop, geyser, car, cooking range, water filter and knitting machine.
- **Leftovers:** two small clusters, sewing machine + tractor (H = 0.50) and stove + watch + turbine (H = 0.35). Seven goods are not scalable: donkey pump, CRT television, solar panel, bicycle, freezer, animal cart and radio.
- **Monotonicity holds:** 0 significant violations in 211 checks.
- **The item order mostly holds:** 2.1% of 2,119 pairwise checks were significant violations, and H^T = 0.71. Of the violations:
  - 87% involve goods of almost equal prevalence (chair, motorcycle, table and refrigerator are all owned by 55%–57% of households);
  - 31% involve climate goods (air cooler, heater, air conditioner, geyser).
- **The same ladder everywhere:**
  - Rank correlation with the national order: 0.98 urban, 0.97 rural.
  - Across provinces it is at least 0.85; Balochistan is the lowest, because chairs and tables are rare there.
- **The scale count works as a wealth index:**
  - Rank correlation with consumption of 0.61, the same as the principal-components index.
  - Quintile agreement (QWK) of 0.62, against 0.57 for the principal-components index.
  - The principal-components index gives negative weights to bicycles and animal carts.
- **Goods outside the ladder:**
  - Solar panels follow the grid, not consumption. 11.1% of grid-only households own a panel, against 71.6% of households that light their homes with solar alone.
  - Bicycles and animal carts become less common as consumption rises.
  - Sewing machines follow whether a woman aged 15-49 lives in the household (51.4% against 33.7%).
  - Motorcycle ownership falls at the top in cities, where cars replace motorcycles, but keeps rising in villages.

## Overlap with Experiment 7

The GCMIB paper ([`../7_gcmib_paper/`](../7_gcmib_paper/)) reports a nine-good ladder (H = 0.55) as one descriptive result. This paper:
- cites it as under review;
- uses the full pool of 32 goods and the complete set of Mokken diagnostics;
- does not repeat its segment sizing or look-alike models.

All nine goods of the GCMIB ladder are in the 20-good scale.

## Files

| File | What it is |
|---|---|
| `analysis.py` | All computations. It writes `paper/numbers.tex`, `paper/tab_*.tex`, `tables/*.csv` and `figures/*`. It takes about 2 minutes. |
| `paper/main.tex`, `paper/refs.bib` | The manuscript. Every number is a `\V{name}` macro taken from `numbers.tex`. |
| `tables/main_scale.csv` | The 20-good scale: prevalence, H_i, SE and conditional ownership. |
| `tables/iio_checks.csv` | Every pairwise check of the item ordering. |
| `tables/subgroups.csv`, `index_comparison.csv`, `score_profile.csv`, `ownership_by_segment.csv`, `item_prevalence.csv` | Tables behind the paper. |

## Re-running

```
python analysis.py
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```
