# Response to the Google Deep Review (25 December 2026)

Review file: `main - Deep Review Report.pdf`. The paper before these changes is kept as `main_v4_8pages.tex` / `.pdf` (8 pages). The revised paper is `Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25.pdf` (was `main.pdf`) (9 pages). Nothing was cut. Every new number comes from `../analysis.py`.

## Main weaknesses

| # | Comment | What was done |
|---|---|---|
| 1 | Gap with World Bank estimates unexplained; consumption aggregate underspecified; CPI not fieldwork-weighted | **Methods III-B:** states the exact rules: all 285 Section 6A items; 14-day, monthly and 12-month recall conversions; no exclusions; shares of durable purchases (3.3%), health (3.2%) and ceremonies (3.4%). **Results IV-A**, new tests: excluding durable purchases cuts the gap to 0.7–1.6 points; also excluding health and ceremonies puts the shares 0.8–4.1 points below the World Bank's, so the World Bank's estimates lie within the range of standard aggregate choices. A CPI weighted by interview year (33% in 2024) changes the shares by 0.2–0.3 points. **Table II:** new column "Alt." combines all three changes. |
| 2 | Counting hard labels distorts segment sizes | **Table IV:** three new rows: true shares, hard-label shares and probability-averaged shares. **Text:** hard labels put 50.9% in the vulnerable segment (+10.1 points); averaging probabilities is within 0.3 points of every segment's true share; multi-class Brier 0.526 vs 0.721; mean calibration gap 0.9 points. Discussion and Conclusion now say segment sizes should be estimated by averaging probabilities. |
| 3 | No linear look-alike baseline and no PCA wealth-index baseline | A logistic regression on the same 31 characteristics was added (Table VII, column "Logit"). It gets the same AUC as gradient boosting (0.91–0.95), now noted as a managerial point: a simple scorecard works. A Filmer–Pritchett asset index (first principal component of 17 indicators) was added as an unsupervised benchmark: 44.6%, κ = 0.23, against 58.9%, κ = 0.43, for the model ranked the same way. |
| 4 | Look-alike affordability; poor share not shown; uniform 0.5 cut-off | **Table VIII (new; the old Table VII was split into two):** poor/extreme-poor share of look-alikes (46% refrigerator, 44% washing machine); an owner-median cut-off for each good; a probability-weighted count (Σp) that needs no cut-off. **Text IV-F and V-B:** affordability caveat. The 0.5 cut-off is justified as "more likely than not to own". |
| 5 | HIES 2018–19 missing from the trend comparison | **Not done.** The 2018–19 microdata are not on this machine, and PBS's published 2018–19 reports have no durable-ownership table (checked). Added as a stated limitation (V-C) and as the first item for future research. |
| 6 | Reproducibility gaps; flexible budget includes necessities | **III-D:** full list of the 32 features (province = 4 indicators; the 11 durables named). **III-F:** what "−dur." keeps; all look-alike probabilities confirmed as out-of-fold with the same settings. **KNN:** now uses the same five PSU folds, standardises on training rows only, tunes k within each fold and weights neighbour votes by household weight. **CLR:** zero-share rule stated (14% of cells are zero). **Table I:** flexible budget labelled an upper bound, and a new "Narrow" column excludes clothing and personal care ($123 vulnerable, $259 middle class). |

## Detailed comments

| Section | Comment | What was done |
|---|---|---|
| Abstract | 1.5–2.7 range refers to three lines, not two | Now reads "Across the three World Bank poverty lines …" |
| Abstract | κ and H not named | "Cohen's κ" and "Loevinger's H" |
| Intro | Gap claim on proxy means tests too broad | Narrowed: market-research firms use similar characteristics but do not publish their methods; "to our knowledge" no published market research on Pakistan sizes or predicts the World Bank segments |
| Lit. II-B | Missing ML-PMT and PCA asset-index literature | Added McBride & Nichols (2018) and Filmer & Pritchett (2001); also Forman (2008) and Bella et al. (2010) for probability averaging. All four were already checked against Crossref for Paper A. |
| Lit. II-A/B | "Income-based" vs consumption | "Consumption-based segments". Ghani (2014) is described as defining classes by consumption per person, which is correct. |
| Intro | Karnani summarised imprecisely | Now: purchasing power overestimated, and the poor gain more when firms treat them as producers |
| II-A | PSLM not spelled out | Spelled out |
| III-D/F | KNN split, weights and CLR zeros; out-of-fold look-alikes; 32-feature list; −dur. scope | All addressed (see weakness 6) |
| III-B | Aggregate rules; CPI period | See weakness 1 |
| IV-B | Classifier vs GB-PMT recall | Added: GB-PMT finds more poor (48.7%) and affluent (22.5%) households. The classifier is kept as the main model because segment-size estimates need a probability for each segment. |
| IV-B | Missing "and"; importance metric | Fixed; "by permutation importance in a held-out PSU fold" |
| IV-C | Flexible budget includes necessities | See weakness 6 |
| IV-G | Asset values unit | "in 2023 PPP dollars" |
| V-C | Top-tail under-coverage and cut-off dependence missing from limitations | Both added |

## Changed numbers

Only the KNN results moved, because KNN is now validated with the same five PSU folds as the other models:

- **Budget shares:** accuracy 47.9% → 48.2%, κ 0.24 → 0.22, within one segment 88.6% → 88.5%. k = 51 before; k = 51–101 now, chosen within each fold.
- **Log-ratio version:** 45.5% → 46.7%.

All other numbers already in the paper are unchanged (checked against the committed `numbers.tex`).
