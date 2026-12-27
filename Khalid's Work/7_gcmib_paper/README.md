# Experiment 7: conference paper for GCMIB 2027 (Lahore, 26 January 2027)

**Paper:** [`paper/Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.pdf`](paper/Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.pdf), *Consumer Segmentation of Pakistani Households Using World Bank Poverty Lines and Machine Learning: Evidence from HIES 2024-25*. It is 9 pages in ICLBM proceedings format (IEEE two-column conference layout, numbered references, 36 references, all checked against Crossref, the publisher or the source document). Earlier versions are kept as `paper/main_v1_article_style.tex` (article style), `paper/main_v2_before_review.tex` (before the first external review), `paper/main_v3_before_review2.pdf` (before the second and third reviews, 24 December 2026; PDF only) and `paper/main_v4_8pages.tex`/`.pdf` (before the Google Deep Review of 25 December 2026). What changed for each Deep Review comment is listed in `paper/deep_review_response.md`.
**Track:** Marketing Strategies and Consumer Insights, under the topics *Consumer Behavior, Market Segmentation and Insights* and *Marketing Analytics and Data-Driven Decision Making*.

**Unit:** the household. Every share is % of households, weighted by the household weight. **Money:** 2023 PPP dollars, $1 = Rs 67.96.

## Classes: World Bank lines

The World Bank lines (June 2025 update) are in 2021 PPP dollars. They are expressed in 2023 PPP dollars by US CPI inflation from 2021 to 2023 (×1.1245):

| Segment | 2021 PPP $ / day | 2023 PPP $ / day | % of households |
|---|---|---|---:|
| Extreme poor | < 3.00 | < 3.37 | 17.0 |
| Poor | 3.00–4.20 | 3.37–4.72 | 21.7 |
| Vulnerable | 4.20–8.30 | 4.72–9.33 | 40.8 |
| Middle class | 8.30–28 | 9.33–31.49 | 19.0 |
| Affluent | > 28 | > 31.49 | 1.5 |

These are **not** the $3/$6/$10/$20 lines or the MAC (≥ $6) definition used in Experiments 1–6.

## What the paper adds to Experiments 1–6

- **Check against the World Bank:**
  - The population shares above $3.00, $4.20 and $8.30 are 1.5–2.7 points above the World Bank's HIES 2024-25 estimates (Poverty and Equity Brief, October 2026: 23.0%, 47.9% and 87.1% of people below each line). At $8.30 that is 21% higher in relative terms.
  - A food price index by province × area × quarter (unit values of 42 food items) leaves the shares unchanged, so regional prices do not explain the gap.
  - The consumption aggregate explains it. Excluding durable purchases (27 items, 3.3% of consumption) cuts the gap to 0.7–1.6 points, and also excluding health and ceremonial spending puts the shares 0.8–4.1 points *below* the World Bank's. A CPI weighted by interview year (33% of households in 2024; Rs 68.37) changes little. Table II's column Alt. combines all three.
  - The conversion inputs are now stated in the paper (PPP 2023 = 59.28, PPP 2021 = 42.53, CPI values). Both routes give the same rupee lines, because the World Bank extrapolates PPP factors by relative inflation.
- **Robustness:** results without imputed rent, with a square-root equivalence scale, and with cash purchases only.
- **K-means comparison:** boundaries $3.39, $5.51, $9.25 and $19.49 against the World Bank lines. 86.0% of households fall in the same segment under both (κ = 0.81).
- **Identification without consumption data** (all models: PSU folds, household weights):
  - Gradient boosting on 32 survey characteristics: 59.6% correct, κ = 0.42, 95.2% within one segment (a constant guess gets 81.5% within one). Repeating the cross-validation moves accuracy by 0.1 points (SD).
  - The paper includes the confusion matrix and per-segment precision.
  - Proxy-means-test benchmarks: OLS 56.5%, gradient-boosting regression 60.0%.
  - An 8-question screener gets 54.8%.
  - Budget-share KNN gets only 48.2%. It uses the same five PSU folds, k is tuned within each fold, standardisation is fitted on training rows only, and neighbours vote with household weights.
  - Counting predicted labels puts 50.9% in the vulnerable segment (true 40.8%); averaging the predicted probabilities gets every segment within 0.3 points (rows added to Table IV). Multi-class Brier score: 0.526, against 0.721 for constant shares.
  - Unsupervised asset index (first principal component of 17 indicators, Filmer–Pritchett): 44.6%, κ = 0.23, against 58.9% for the model ranked the same way.
- **Ownership differences:** the gap between middle class and vulnerable is 16–26 points raw and 18–29 points after controlling for household size, area and province.
- **Cumulative order:**
  - Mokken H = 0.55 over 9 goods (SE 0.005): 0.56 urban, 0.49 rural; 0.47 within the common goods and 0.49 within the rare ones.
  - Automated item selection gives a 12-good scale with H = 0.49 that excludes only solar panels.
- **Look-alike households:**
  - The main model uses no consumption (AUC 0.91–0.95). Adding consumption gives 0.91–0.96; dropping the other durables gives 0.85–0.90.
  - A logistic regression on the same 31 characteristics gets the same AUC as gradient boosting.
  - The paper also reports average precision and Brier score (Table VII). Table VIII gives counts at cut-offs 0.4, 0.5 and 0.6, at each good's owner-median score and as the sum of probabilities, and where the look-alikes sit (poor, vulnerable, middle class+, rural). 46% of refrigerator and 44% of washing-machine look-alikes are poor or extreme poor.
- **Tables:**
  - Table I has a flexible budget (after food, housing, education, health and transport; an upper bound), a narrow budget (also without clothing and personal care) and actual furnishings spending.
  - New tables: area and province; income sources and assets with SEs.
  - Fig. 1 (segment bars) was dropped, because Table I has the same numbers.
- **Trend:** all-Pakistan durable ownership, 2010-11 (Ghani 2014, Table 10) against 2024-25.

## Files

| File | What it is |
|---|---|
| `analysis.py` | Computes every number, table and figure (about 12 minutes) |
| `figures/` | Figures (PDF for LaTeX, PNG for viewing); the paper uses fig2–fig4 |
| `tables/` | CSV results, `numbers.csv` (every number in the text) and `run_log.txt` |
| `paper/Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.tex` | The paper. Numbers come from `paper/numbers.tex` via `\V{name}`, and tables from `paper/tab_*.tex` |
| `paper/refs.bib` | References |
| `word/Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.docx` | **The paper for submission**, in ICLBM's Word paper template (`word/ICLBM_Sample_Paper.docx`, their `Sample_Paper.doc` saved as .docx): A4, two columns, Calibri, 9 pages. Built by `word/make_word.py` from the LaTeX source, `numbers.tex`, the `tab_*.tex` tables, the figure PDFs and the .aux/.bbl, so its text and numbers are the same as the PDF |
| `abstract/GCMIB2027_Abstract_Siddiqui.docx` | Abstract for submission, in the layout of ICLBM's abstract template. Rebuild with `node abstract/make_abstract.js <this folder> <output.docx>` (needs `npm install docx`); it takes the text from `paper/Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.tex` and the numbers from `tables/numbers.csv` |

## Rebuilding

```
python analysis.py
cd paper
pdflatex Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25 && bibtex Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25 && pdflatex Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25 && pdflatex Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25
cd ../word
python make_word.py          # Word version; run LaTeX first (it reads the .aux and .bbl)
```

Never type a number into `Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.tex` by hand. Change `analysis.py` and rebuild.

**Author:** Khalid Khurshid Siddiqui, Al-Ghazali University (sole author).

**Submission:** ICLBM asks for the full paper in Word (4-10 pages), so submit the .docx in `word/`. Their registration fee covers 6 pages; each further page is US$20.
