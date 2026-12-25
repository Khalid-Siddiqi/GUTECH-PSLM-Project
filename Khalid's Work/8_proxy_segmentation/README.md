# Experiment 8: consumption segments without consumption data (methods paper)

**Paper:** [`paper/main.pdf`](paper/main.pdf), *Identifying Consumption-Based Household Segments without Consumption Data: Machine Learning, Proxy Means Tests and Market Sizing in Pakistan*, by Khalid Khurshid Siddiqui (sole author).
- Format: ICLBM proceedings style like the GCMIB paper (IEEE two-column conference layout, numbered references), 7 pages. The single-column journal version (author-year references) is kept as `paper/main_journal.tex` / `main_journal.pdf`. 26 references, each checked against Crossref or the issuing body.
- Possible journals: *Journal of Marketing Analytics*, *International Journal of Market Research*, *Journal of Business Research*.
- For a journal, start from `main_journal.tex` and change it to the journal's template.

**Unit:** the household. Every model, metric and share is weighted by the household weight. **Money:** 2023 PPP dollars, $1 = Rs 67.96. **Segments:** the World Bank lines, as in Experiment 7.

## Question

A market research survey or a customer database has a few facts about each household but no consumption data. How well can these facts recover the five consumption segments? How should segment sizes be estimated, nationally and for small areas? How many questions are needed? Does a model trained in some provinces work in another?

## Design

- **Questions:** 29 questions, which give 32 model columns: location, household composition, the head, education, economic activity, connectivity and 11 durable goods.
- **Methods:**
  - KNN;
  - multinomial logit;
  - ordered logit;
  - OLS proxy means test;
  - random forest;
  - gradient-boosting regression;
  - gradient-boosting classifier;
  - a constant baseline for comparison.
- **Validation:** out-of-fold predictions from 5 folds formed by PSU, with segment shares kept similar across folds.
- **Share estimates:** classify and count (CC) against probability averaging (PA). These are tested nationally and in each of the 158 strata (127 rural districts and 31 urban divisions).
- **Question budget:** questions are ranked by permutation importance inside each training fold, and the model is refitted with the top q questions. An 8-question screener chosen in advance is also tested.
- **Transfer:** each province is left out of training in turn.

## Main results

See `tables/run_log.txt` and `tables/numbers.csv` for every number.

- **Best classifier:** gradient-boosting regression, 60.0% correct (QWK 0.73, 96.9% within one segment).
  - OLS proxy means test: 56.5%.
  - Constant guess: 40.8%, and 81.5% within one segment.
  - The OLS proxy means test finds only 5.0% of affluent households.
- **Targeting:** whatever the method, 20%–25% of the households flagged as middle class or above are not. The best model misses 36% of the true middle class and above.
- **Market sizing: aggregation matters more than the model.**
  - Classify and count overstates the vulnerable segment by about 10 points.
  - Probability averaging reproduces every national share within a fraction of a point.
- **Small areas (158 strata), share of middle class and above:**

  | Estimate | Mean absolute error |
  |---|---|
  | National share used in every stratum | 11.3 points |
  | Province × urban/rural share | 6.1 points |
  | Gradient boosting with probability averaging | 3.8 points (r = 0.87) |

  The survey's own stratum estimates have a standard error of about 2 points.
- **Question budget:**
  - 8 questions give about 84% of the full model's κ, and 15 questions give 95%.
  - Household size and refrigerator ownership are among the top questions in every fold.
  - The 8-question screener chosen in advance gets 54.8%, against 55.5% for the best 8 questions.
- **Transfer:** accuracy falls by 1–3 points in a province the model has not seen. The estimated share of middle class and above is within 3.4 points of the survey value.

## Overlap with Experiment 7

The GCMIB paper ([`../7_gcmib_paper/`](../7_gcmib_paper/)) reports the gradient-boosting classifier, the two proxy-means-test benchmarks and the 8-question screener in its Section 8. This paper cites it as under review and adds:
- the comparison of seven methods;
- targeting errors;
- classify and count against probability averaging;
- small-area estimates;
- the question-budget curve;
- the province transfer test.

Mention the overlap in the cover letter.

## Files

| File | What it is |
|---|---|
| `analysis.py` | All computations. It writes `paper/numbers.tex`, `paper/tab_*.tex`, `tables/*.csv` and `figures/*`. It takes about 20 minutes on 12 cores. |
| `paper/main.tex`, `paper/refs.bib` | The manuscript. Every number is a `\V{name}` macro taken from `numbers.tex`. |
| `tables/methods.csv` | All metrics for every method. |
| `tables/area_shares.csv` | Survey and model shares for each stratum. |
| `tables/question_budget.csv`, `question_rank_count.csv` | The question-budget curve and how often each question was ranked in the top 8. |
| `tables/province_transfer.csv` | The leave-one-province-out results. |

## Re-running

```
python analysis.py
cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```
