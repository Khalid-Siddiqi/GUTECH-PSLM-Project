# HIES 2024-25: Phase 1 cleaning + QC pipeline

Reads the Stata `.dta` microdata, writes cleaned **per-file** outputs, a codebook and a QC report.
It never modifies the originals (each run records a SHA-256 of every source file before and after).

**Scope: Phase 1 only.** No research question, no target variable, no analysis/modelling table, no imputation.
Choosing a question and building an analysis table is **Phase 2 and out of scope here**.

## Run it

```bash
pip install -r requirements.txt

# folder that contains the .dta files (searched recursively: "Stata data/", flat files, ...)
python -m src.clean_hies --data-dir "path/to/HIES 2024_2025" --force-expectations
```

`--force-expectations` checks row/household counts against the README's table (built into `config/file_specs.yaml`) even when no README file sits next to the data.

Or edit the `DATA_DIR` constant at the top of `src/clean_hies.py` and run without arguments.
Run it from this project folder (it can sit anywhere; or copy `src/`, `config/`, `tests/` into the downloaded folder).

| option | meaning |
|---|---|
| `--out-dir outputs` | output folder (refused if it is a folder holding source `.dta` files) |
| `--only weight sec_05m4_fies` | process just these file stems |
| `--readme PATH` / `--force-expectations` | enable README row/household checks (auto-on if a `README*` is found next to the data) |
| `--no-csv` | parquet only |
| `--attach-weights` | add a `weight_psu` column to cleaned outputs (default: weights are merged for QC only) |
| `--probe-rows N` | rows per file for the Stata extended-missing probe (0 = all) |
| `--fail-fast` | stop at the first failed file (default: keep going, report every file) |

Exit code is 1 if any file failed or any check is FAIL (WARN does not fail the run).
Tests: `python -m pytest` (synthetic data only; no HIES files needed).

## Outputs (under `outputs/`)

```
cleaned/<file>.parquet|.csv              cleaned file, original grain (CSV only if rows <= 1,048,575)
cleaned/<file>__item_totals_excluded.*   total/header rows removed from item files (kept, not lost)
codebook/codebook_variables.csv          every column: raw label, label set, dtype (+ derived columns)
codebook/codebook_values.csv             every code: raw label, effective label, override source
qc/qc_report.md  (+ .json, qc_checks.csv, qc_summary.csv)     batch report for ALL .dta files
                                         statuses: FAIL, WARN, REVIEWED (known & accepted, see config/reviewed_exceptions.yaml), PASS, INFO, SKIP
qc/sentinel_replacements.csv             exact counts per (file, column, code)
qc/structural_codes_counts.csv           documented non-DK codes kept raw (e.g. parent id 98/99)
qc/flagged_item_codes.csv                undocumented header/total-looking codes (kept; review them)
qc/dk_label_candidates.csv               every value label that says don't-know/refused + whether a sentinel rule exists
qc/item_code_audit__<file>.csv           every item code with row/household counts and status
qc/run.log
```

## Questionnaire findings

`docs/questionnaire_findings.md` records what the Male/Female questionnaires add to the README (e.g. age 99 = "100 or older", Part A item
headers end in `00` not `000`, yes/no codes inside Section 8A, mixed recall periods, who is eligible for which file) and exactly how each
finding is reflected in `config/`. **Read it before extending `sentinels.yaml`.**

## What is automated

- **Load/LFS:** `pd.read_stata(..., convert_categoricals=False)`; Git LFS pointer files fail with a clear message (other files continue).
- **Strings:** strip whitespace; `""` and `NULL` (any case) become `pd.NA`. No zero-filling.
- **Keys:** float IDs cast to `Int64` (non-integer values are an error, never rounded). `hhcode = prcode*1000+hhno`
  is **asserted** on files that have all three columns (before any backfill), `hhno < 1000` is asserted, and `hhcode` is derived
  where missing (e.g. `sec_05m3_wastemanagment`). Persons are `(hhcode, idc)`; nothing joins on `hhno`/`idc` alone.
- **Naming:** `quater` / `quarter` unified to `quarter`. **Islamabad:** `is_islamabad` from the first digit of integer `prcode`.
- **Weights:** `weight.dta` must have unique `prcode` (assertion); merged many-to-one (`validate="m:1"`); unmatched prcodes and match rate
  reported; weighted totals are reported at an explicit grain (distinct households / persons) and **never summed over item rows**.
- **Codebook:** labels via `StataReader`; documented overrides (Sec_04e region labels, FIES 98/99) change only the *effective* label, raw is kept.
  Stata extended missings (`.a`-`.z`) are probed once per file.
- **Sentinels:** only via `config/sentinels.yaml`, scoped to `(file, column)`: FIES `q1-q8` 98/99 plus 11 yes/no/DK and numeric-DK columns whose own
  value labels say "dk". An audit column `<col>__sentinel` keeps the original code, so every rule is reversible. Other DK-looking codes are recorded in `config/dk_decisions.yaml`.
- **Known exceptions:** `config/reviewed_exceptions.yaml` downgrades a specific accepted FAIL/WARN to REVIEWED, only while its numbers stay the same.
- **Item files:** README totals, questionnaire header lines and the README `*000` rule are excluded (`config/item_totals.yaml`). Other multiples of 100 are *flagged*, not dropped. Non-rupee codes (yes/no, district, country, relationship, acres) are counted and range-checked, never altered.
- **QC:** uniqueness at the grain (`config/file_specs.yaml`), row/household counts vs README, dtype notes, everything above.

## Intentionally deferred / left raw (needs the questionnaires, not a guess)

- **Skip-pattern blanks stay missing** (not zero). No eligibility/skip logic is inferred.
- **Other DK/refused codes** are *not* nulled: they are answer categories whose code differs per question. Use `qc/dk_label_candidates.csv` + the findings doc to decide per column, then add a rule to `sentinels.yaml`.
- **Roster age 99 (= 100 or older) and DOB 0 (= unknown)** are real information, kept raw and counted.
- **Roster parent/spouse id 98 = not alive, 99 = not in household** are real information, kept raw (counted in QC). Never join them to `idc`.
- **Recall periods are mixed** in Sec 6A (14 days / month / 12 months) and Sec 8A holds district/country/relationship codes in `c02`. Nothing is annualised, summed or reinterpreted.
- **No outlier handling** of income/consumption; no winsorizing.
- **Extended missings** become plain NaN on read (pandas limitation); the probe only tells you whether any exist.
- `config/file_specs.yaml` marks three grains as `assumed` (3A, 3B, 11AB: README does not spell out the key); a duplicate there is WARN, not FAIL. 3A/3B were unique on (hhcode, idc) in the real run; 11AB needed `idc` added to the key.
- Item-column names for Sec 7/8A/9/10/11 are tried as `itc` then `code`; the QC report states which was used.
- A local `stata_to_csv.py`, if present, is only detected, not parsed: compare its overrides with `config/label_overrides.yaml`.
