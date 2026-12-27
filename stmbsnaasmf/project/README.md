# HIES 2024-25 course project

Data story: **The last connected person** — food insecurity, digital access, and health-information seeking in Pakistan.

## Questions

1. Where is moderate or severe food insecurity concentrated?
2. Who is left out of meaningful digital access: phones, internet, and accounts?
3. Do those gaps also show up in health-information seeking and child care?
4. As consumption rises, do phone ownership and account gaps close, including inside rural and urban homes, and does Ghani's durable ladder still hold?
5. Can a model flag at-risk households, explain the flag, and retrieve similar households?

## Building blocks

| Block | Where it appears |
|---|---|
| Big data | 2.25 million cleaned consumption rows, annualised into consumption ranks |
| Social network analysis | Within-household kinship graphs only; families are not linked to each other |
| Information retrieval | TF-IDF food-basket documents and nearest-neighbour retrieval |
| Machine learning | Logistic regression and LightGBM for food-insecurity risk |
| Explainability | SHAP values for the LightGBM model |

NLP is not used. The microdata are coded survey responses.

## Run

```bash
python -m pip install -r project/requirements.txt
python project/src/run_pipeline.py
```

Then open:

- `project/notebooks/hies_food_digital_health.ipynb`
- `project/report/data_story.md`

Cleaned inputs are read from `outputs/cleaned/`. Results are written to `project/outputs/`.
