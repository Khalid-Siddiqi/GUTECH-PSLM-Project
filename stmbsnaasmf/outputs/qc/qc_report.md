# HIES 2024-25 Phase 1 QC report

- Run: 2026-12-07T08:29:59  |  data dir: `C:\STM\GU Tech\0 Masters\Fall 2026\Foundations Of Data Science\0 PSLM Dataset\Stata data`
- Files found: **26**, failed: **0**, checks FAIL: **1**, WARN: **4**
- Status legend: FAIL needs fixing, WARN needs a human look, PASS ok, INFO context, SKIP not run (reason given)

## Run-level checks

- **WARN** `dk_label_candidates`: 45 (file, column, code) value labels mention don't-know/refused; 29 have NO rule in config/sentinels.yaml. See qc/dk_label_candidates.csv: decide per column whether the code is a missing marker or a real answer.
- **PASS** `weight_file`: 2,153 PSU weights loaded; prcode unique
- **SKIP** `readme_expectations`: no README found near the data folder: row/household expectation checks skipped (use --readme or --force-expectations)

## Overview

| file | status | grain | rows raw | rows clean | households | FAIL | WARN |
|---|---|---|---:|---:|---:|---:|---:|
| weight.dta | OK | psu | 2,153 | 2,153 |  | 0 | 0 |
| plist_roster.dta | OK | person | 184,564 | 184,564 | 30,123 | 0 | 0 |
| sec_02c_ict.dta | OK | person | 161,203 | 161,203 | 30,123 | 1 | 0 |
| Sec_03a_diarrhoea.dta | OK | person | 22,934 | 22,934 | 13,964 | 0 | 0 |
| Sec_03b_immunisation.dta | OK | person | 22,934 | 22,934 | 13,964 | 0 | 0 |
| sec_03c_malaria.dta | OK | person | 183,967 | 183,967 | 30,123 | 0 | 0 |
| Sec_04a_pregnancyhistory.dta | OK | person | 44,103 | 44,103 | 27,526 | 0 | 0 |
| sec_04b_maternityhistory.dta | OK | person | 80,978 | 80,978 | 21,255 | 0 | 0 |
| sec_04c_familyplanning.dta | OK | person | 28,567 | 28,567 | 24,236 | 0 | 0 |
| Sec_04d_pre_post_natal.dta | OK | person | 29,601 | 29,601 | 24,897 | 0 | 0 |
| Sec_04e_decisionmaking.dta | OK | person | 44,155 | 44,155 | 27,533 | 0 | 0 |
| sec_05m1_housingchar.dta | OK | household | 30,123 | 30,123 | 30,123 | 0 | 0 |
| sec_05m2_watersanitation.dta | OK | household | 30,123 | 30,123 | 30,123 | 0 | 0 |
| sec_05m3_wastemanagment.dta | OK | household | 30,123 | 30,123 | 30,123 | 0 | 0 |
| sec_05m4_fies.dta | OK | household | 30,123 | 30,123 | 30,123 | 0 | 0 |
| sec_10a_agrisheet.dta | OK | item | 150,530 | 139,703 | 5,447 | 0 | 0 |
| sec_10b_livestock.dta | OK | item | 60,704 | 42,856 | 5,953 | 0 | 0 |
| sec_11ab_nonagri.dta | OK | business_item | 128,699 | 108,995 | 6,218 | 0 | 1 |
| sec_1b_emp_income.dta | OK | person | 134,468 | 134,468 | 30,123 | 0 | 0 |
| sec_2ab_education.dta | OK | person | 170,901 | 170,901 | 30,123 | 0 | 0 |
| sec_6a_consum_exp.dta | OK | item | 2,396,159 | 2,252,450 | 30,123 | 0 | 0 |
| sec_7.dta | OK | item | 275,914 | 245,812 | 30,102 | 0 | 0 |
| sec_8a.dta | OK | item | 1,204,354 | 1,144,136 | 30,109 | 0 | 2 |
| sec_9a.dta | OK | item | 149,868 | 119,906 | 29,981 | 0 | 0 |
| sec_9b.dta | OK | item | 632,119 | 632,119 | 30,108 | 0 | 0 |
| section_info.dta | OK | household | 30,123 | 30,123 | 30,123 | 0 | 0 |

## Per-file detail

### weight.dta  (OK)
`weight.dta`, grain: psu

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `weight_prcode_unique`: 2,153 PSU rows, prcode unique; weight min/median/max = 222.2/1499.2/4294.2; 0 null, 0 non-positive
- **PASS** `uniqueness`: 2,153 rows unique on ['prcode'] (psu, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64
- **INFO** `hhcode_formula`: no hhcode and no prcode+hhno: file has no household key
- **INFO** `codebook`: 2 variables, 0 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 2,153 rows probed
- **INFO** `islamabad_flag`: 16 Islamabad rows
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- outputs: `cleaned\weight.parquet`, `cleaned\weight.csv`

### plist_roster.dta  (OK)
`plist_roster.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 184,564 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 184,564/184,564 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `weight_copy_consistency`: file's own `weight` column vs weight file on 184,564 rows: 0 differ
- **PASS** `uniqueness`: 184,564 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 20 variables, 32 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 184,564 rows probed
- **INFO** `islamabad_flag`: 1,296 Islamabad rows; province==2 on 1,296 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `structural_codes`: kept raw (not DK): s1aq07=99 (spouse not in the roster): 5,057; s1aq07=98 (NOT documented for spouse (questionnaire gives only 99): investigate if non-zero): 0; s1aq08=98 (parent not alive): 47,914; s1aq08=99 (parent not in the roster (README: not in the household)): 39,853; s1aq09=98 (parent not alive): 36,618; s1aq09=99 (parent not in the roster (README: not in the household)): 36,787; s1aq51=99 (age 100 or greater (top code: a real age, NOT don't know)): 35; s1aq52=0 (unknown (questionnaire: write 00 for the unknown part)): 86,803; s1aq53=0 (unknown (questionnaire: write 00 for the unknown part)): 85,256; s1aq54=0 (unknown (questionnaire: write 00 for the unknown part)): 0
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123; weighted_persons_rows=240,649,603
- outputs: `cleaned\plist_roster.parquet`, `cleaned\plist_roster.csv`

### sec_02c_ict.dta  (OK)
`sec_02c_ict.dta`, grain: person

- **FAIL** `uniqueness`: 0 rows in 0 duplicated keys; 1 rows with null key part; example None on ['hhcode', 'idc'] (key readme). Rows were NOT dropped.
- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 161,203 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 161,203/161,203 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: float64->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 110 variables, 125 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 161,203 rows probed
- **INFO** `islamabad_flag`: 1,164 Islamabad rows; province==2 on 1,164 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123; weighted_persons_rows=210,990,855
- outputs: `cleaned\sec_02c_ict.parquet`, `cleaned\sec_02c_ict.csv`

### Sec_03a_diarrhoea.dta  (OK)
`Sec_03a_diarrhoea.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 22,934 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 22,934/22,934 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 5
- **PASS** `uniqueness`: 22,934 rows unique on ['hhcode', 'idc'] (person, key assumed)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 5 string columns changed: 112,375 stripped, 2,295 blank->NA, 112,315 'NULL'->NA (no zero-fill)
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 13,964 distinct hhcode
- **INFO** `codebook`: 31 variables, 88 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 22,934 rows probed
- **INFO** `islamabad_flag`: 131 Islamabad rows; province==2 on 131 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=17,861,147; n_distinct_households=13964; weighted_persons_rows=28,971,133
- outputs: `cleaned\Sec_03a_diarrhoea.parquet`, `cleaned\Sec_03a_diarrhoea.csv`

### Sec_03b_immunisation.dta  (OK)
`Sec_03b_immunisation.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 22,934 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 22,934/22,934 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 5
- **PASS** `uniqueness`: 22,934 rows unique on ['hhcode', 'idc'] (person, key assumed)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 2 string columns changed: 44,231 stripped, 1,637 blank->NA, 44,111 'NULL'->NA (no zero-fill)
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 13,964 distinct hhcode
- **INFO** `codebook`: 49 variables, 116 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 22,934 rows probed
- **INFO** `islamabad_flag`: 131 Islamabad rows; province==2 on 131 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=17,861,147; n_distinct_households=13964; weighted_persons_rows=28,971,133
- outputs: `cleaned\Sec_03b_immunisation.parquet`, `cleaned\Sec_03b_immunisation.csv`

### sec_03c_malaria.dta  (OK)
`sec_03c_malaria.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 183,967 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 183,967/183,967 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 183,967 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 2 string columns changed: 358,937 stripped, 8,997 blank->NA, 358,652 'NULL'->NA (no zero-fill)
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 48 variables, 30 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 183,967 rows probed
- **INFO** `islamabad_flag`: 1,293 Islamabad rows; province==2 on 1,293 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123; weighted_persons_rows=239,760,821
- outputs: `cleaned\sec_03c_malaria.parquet`, `cleaned\sec_03c_malaria.csv`

### Sec_04a_pregnancyhistory.dta  (OK)
`Sec_04a_pregnancyhistory.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 44,103 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 44,103/44,103 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 44,103 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 27,526 distinct hhcode
- **INFO** `codebook`: 25 variables, 19 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 44,103 rows probed
- **INFO** `islamabad_flag`: 314 Islamabad rows; province==2 on 314 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=36,524,599; n_distinct_households=27526; weighted_persons_rows=58,610,047
- outputs: `cleaned\Sec_04a_pregnancyhistory.parquet`, `cleaned\Sec_04a_pregnancyhistory.csv`

### sec_04b_maternityhistory.dta  (OK)
`sec_04b_maternityhistory.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 80,978 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 80,978/80,978 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 29
- **PASS** `uniqueness`: 80,978 rows unique on ['hhcode', 'idc', 'ino'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64; ino: int8->Int64
- **INFO** `household_count`: 21,255 distinct hhcode
- **INFO** `codebook`: 18 variables, 14 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 80,978 rows probed
- **INFO** `islamabad_flag`: 459 Islamabad rows; province==2 on 459 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=28,072,043; n_distinct_households=21255; weighted_persons_rows=104,278,826
- outputs: `cleaned\sec_04b_maternityhistory.parquet`, `cleaned\sec_04b_maternityhistory.csv`

### sec_04c_familyplanning.dta  (OK)
`sec_04c_familyplanning.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 28,567 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 28,567/28,567 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 28,567 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 24,236 distinct hhcode
- **INFO** `codebook`: 50 variables, 85 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 28,567 rows probed
- **INFO** `islamabad_flag`: 212 Islamabad rows; province==2 on 212 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=32,011,750; n_distinct_households=24236; weighted_persons_rows=37,514,410
- outputs: `cleaned\sec_04c_familyplanning.parquet`, `cleaned\sec_04c_familyplanning.csv`

### Sec_04d_pre_post_natal.dta  (OK)
`Sec_04d_pre_post_natal.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 29,601 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 29,601/29,601 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 29,601 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 4 string columns changed: 117,972 stripped, 432 blank->NA, 117,617 'NULL'->NA (no zero-fill)
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 24,897 distinct hhcode
- **INFO** `codebook`: 28 variables, 53 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 29,601 rows probed
- **INFO** `islamabad_flag`: 214 Islamabad rows; province==2 on 214 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=32,959,119; n_distinct_households=24897; weighted_persons_rows=38,986,138
- outputs: `cleaned\Sec_04d_pre_post_natal.parquet`, `cleaned\Sec_04d_pre_post_natal.csv`

### Sec_04e_decisionmaking.dta  (OK)
`Sec_04e_decisionmaking.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 44,155 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 44,155/44,155 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 44,155 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 27,533 distinct hhcode
- **INFO** `codebook`: 19 variables, 85 value-label rows; label-set mapping: stata; overrides: region: [1, 2]
- **INFO** `extended_missings`: none found in 44,155 rows probed
- **INFO** `islamabad_flag`: 314 Islamabad rows; province==2 on 314 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=36,534,660; n_distinct_households=27533; weighted_persons_rows=58,664,263
- outputs: `cleaned\Sec_04e_decisionmaking.parquet`, `cleaned\Sec_04e_decisionmaking.csv`

### sec_05m1_housingchar.dta  (OK)
`sec_05m1_housingchar.dta`, grain: household

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 30,123 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 30,123/30,123 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 30,123 rows unique on ['hhcode'] (household, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 8 string columns changed: 240,908 stripped, 68 blank->NA, 235,663 'NULL'->NA (no zero-fill)
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 74 variables, 100 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 30,123 rows probed
- **INFO** `islamabad_flag`: 212 Islamabad rows; province==2 on 212 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123
- outputs: `cleaned\sec_05m1_housingchar.parquet`, `cleaned\sec_05m1_housingchar.csv`

### sec_05m2_watersanitation.dta  (OK)
`sec_05m2_watersanitation.dta`, grain: household

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 30,123 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 30,123/30,123 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 30,123 rows unique on ['hhcode'] (household, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 4 string columns changed: 108,643 stripped, 11,845 blank->NA, 101,601 'NULL'->NA (no zero-fill)
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 30 variables, 108 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 30,123 rows probed
- **INFO** `islamabad_flag`: 212 Islamabad rows; province==2 on 212 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123
- outputs: `cleaned\sec_05m2_watersanitation.parquet`, `cleaned\sec_05m2_watersanitation.csv`

### sec_05m3_wastemanagment.dta  (OK)
`sec_05m3_wastemanagment.dta`, grain: household

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode absent in raw file; derived as prcode*1000+hhno (int64) for 30,123 rows; hhno<1000 asserted
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 30,123/30,123 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 30,123 rows unique on ['hhcode'] (household, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: 2 string columns changed: 55,527 stripped, 4,717 blank->NA, 53,176 'NULL'->NA (no zero-fill)
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 11 variables, 29 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 30,123 rows probed
- **INFO** `islamabad_flag`: 212 Islamabad rows; province==2 on 212 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123
- outputs: `cleaned\sec_05m3_wastemanagment.parquet`, `cleaned\sec_05m3_wastemanagment.csv`

### sec_05m4_fies.dta  (OK)
`sec_05m4_fies.dta`, grain: household

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 30,123 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 30,123/30,123 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 30,123 rows unique on ['hhcode'] (household, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 14 variables, 41 value-label rows; label-set mapping: stata; overrides: q1: [98, 99]; q2: [98, 99]; q3: [98, 99]; q4: [98, 99]; q5: [98, 99]; q6: [98, 99]; q7: [98, 99]; q8: [98, 99]
- **INFO** `extended_missings`: none found in 30,123 rows probed
- **INFO** `islamabad_flag`: 212 Islamabad rows; province==2 on 212 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: replaced by NA (config columns only): q1=378, q2=396, q3=553, q4=789, q5=900, q6=1,120, q7=1,199, q8=1,214
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123
- outputs: `cleaned\sec_05m4_fies.parquet`, `cleaned\sec_05m4_fies.csv`

### sec_10a_agrisheet.dta  (OK)
`sec_10a_agrisheet.dta`, grain: item

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 150,530 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 139,703/139,703 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 1001
- **PASS** `uniqueness`: 139,703 rows unique on ['hhcode', 'code'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64; code: int16->Int64
- **INFO** `household_count`: 5,447 distinct hhcode
- **INFO** `codebook`: 14 variables, 30 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 150,530 rows probed
- **INFO** `islamabad_flag`: 55 Islamabad rows; province==2 on 55 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `code`: excluded 10,827 rows (README totals [135, 150]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `non_amount_code`: code 101 (yes_no): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 103 (yes_no): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 106 (yes_no): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 102 (acres): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 104 (acres): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 109 (acres): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 110 (acres): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 111 (acres): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 112 (acres): 5,432 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=6,725,589; n_distinct_households=5441; note=item-grain rows are NOT summed; only distinct households are weighted
- outputs: `cleaned\sec_10a_agrisheet.parquet`, `cleaned\sec_10a_agrisheet.csv`, `cleaned\sec_10a_agrisheet__item_totals_excluded.parquet`

### sec_10b_livestock.dta  (OK)
`sec_10b_livestock.dta`, grain: item

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 60,704 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 42,856/42,856 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 941
- **PASS** `uniqueness`: 42,856 rows unique on ['hhcode', 'code'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64; code: int16->Int64
- **INFO** `household_count`: 5,953 distinct hhcode
- **INFO** `codebook`: 17 variables, 43 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 60,704 rows probed
- **INFO** `islamabad_flag`: 15 Islamabad rows; province==2 on 15 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `code`: excluded 17,848 rows (README totals [165, 180, 195]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=7,536,683; n_distinct_households=5947; note=item-grain rows are NOT summed; only distinct households are weighted
- outputs: `cleaned\sec_10b_livestock.parquet`, `cleaned\sec_10b_livestock.csv`, `cleaned\sec_10b_livestock__item_totals_excluded.parquet`

### sec_11ab_nonagri.dta  (OK)
`sec_11ab_nonagri.dta`, grain: business_item

- **WARN** `uniqueness`: 16,750 rows in 7,823 duplicated keys; 0 rows with null key part; example {'hhcode': 11021005060, 'sheetno': 1, 'code': 201} on ['hhcode', 'sheetno', 'code'] (key assumed). Rows were NOT dropped.
- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 128,699 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 108,995/108,995 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 328
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64; code: int16->Int64; ind_code: float64->Int64; sheetno: int8->Int64
- **INFO** `household_count`: 6,218 distinct hhcode
- **INFO** `codebook`: 14 variables, 486 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 128,699 rows probed
- **INFO** `islamabad_flag`: 1,326 Islamabad rows; province==2 on 1,326 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `code`: excluded 19,704 rows (README totals [220, 230, 250, 265, 285]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `non_amount_code`: code 292 (yes_no): 6,796 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 293 (percent): 6,821 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=8,668,560; n_distinct_households=6162; note=item-grain rows are NOT summed; only distinct households are weighted
- **INFO** `consistency_s11a*s11b=s11c`: 700 of 54,306 rows differ (1.29%); README 7 says ~99% of rows satisfy it; Male questionnaire Section 11: A = average amount per month, B = number of months, C = total. Rows were NOT changed.
- outputs: `cleaned\sec_11ab_nonagri.parquet`, `cleaned\sec_11ab_nonagri.csv`, `cleaned\sec_11ab_nonagri__item_totals_excluded.parquet`

### sec_1b_emp_income.dta  (OK)
`sec_1b_emp_income.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 134,468 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 134,468/134,468 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 134,468 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 35 variables, 58 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 134,468 rows probed
- **INFO** `islamabad_flag`: 994 Islamabad rows; province==2 on 994 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123; weighted_persons_rows=177,701,168
- outputs: `cleaned\sec_1b_emp_income.parquet`, `cleaned\sec_1b_emp_income.csv`

### sec_2ab_education.dta  (OK)
`sec_2ab_education.dta`, grain: person

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 170,901 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 170,901/170,901 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 170,901 rows unique on ['hhcode', 'idc'] (person, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; idc: int8->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 20 variables, 134 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 170,901 rows probed
- **INFO** `islamabad_flag`: 1,222 Islamabad rows; province==2 on 1,222 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123; weighted_persons_rows=223,189,452
- outputs: `cleaned\sec_2ab_education.parquet`, `cleaned\sec_2ab_education.csv`

### sec_6a_consum_exp.dta  (OK)
`sec_6a_consum_exp.dta`, grain: item

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 2,396,159 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 2,252,450/2,252,450 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 2,252,450 rows unique on ['hhcode', 'itc'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; itc: int32->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 17 variables, 314 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 250,000 rows probed (first rows only)
- **INFO** `islamabad_flag`: 20,671 Islamabad rows; province==2 on 20,671 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `itc`: excluded 143,709 rows (README totals [1000, 2000, 4000, 5000, 6000]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123; note=item-grain rows are NOT summed; only distinct households are weighted
- **INFO** `csv_output`: parquet only: 2,252,450 rows exceed the Excel/CSV row limit (1,048,575)
- outputs: `cleaned\sec_6a_consum_exp.parquet`, `cleaned\sec_6a_consum_exp__item_totals_excluded.parquet`

### sec_7.dta  (OK)
`sec_7.dta`, grain: item

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 275,914 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 245,812/245,812 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 245,812 rows unique on ['hhcode', 'itc'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; itc: int16->Int64
- **INFO** `household_count`: 30,102 distinct hhcode
- **INFO** `codebook`: 10 variables, 42 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 250,000 rows probed (first rows only)
- **INFO** `islamabad_flag`: 2,958 Islamabad rows; province==2 on 2,958 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `itc`: excluded 30,102 rows (README totals [700]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=39,331,327; n_distinct_households=29305; note=item-grain rows are NOT summed; only distinct households are weighted
- outputs: `cleaned\sec_7.parquet`, `cleaned\sec_7.csv`, `cleaned\sec_7__item_totals_excluded.parquet`

### sec_8a.dta  (OK)
`sec_8a.dta`, grain: item

- **WARN** `non_amount_code`: code 810 (relationship_code): 30,108 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 4 rows (e.g. [0.0])
- **WARN** `non_amount_code`: code 840 (relationship_code): 30,108 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 4 rows (e.g. [0.0])
- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 1,204,354 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 1,144,136/1,144,136 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 1,144,136 rows unique on ['hhcode', 'code'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; code: int16->Int64
- **INFO** `household_count`: 30,109 distinct hhcode
- **INFO** `codebook`: 8 variables, 46 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 250,000 rows probed (first rows only)
- **INFO** `islamabad_flag`: 8,480 Islamabad rows; province==2 on 8,480 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `code`: excluded 60,218 rows (README totals [800, 850]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `non_amount_code`: code 803 (district_code): 30,108 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 833 (district_code): 30,108 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 809 (country_code): 30,108 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 839 (country_code): 30,108 rows hold a non-rupee value; keep out of rupee sums
- **INFO** `non_amount_code`: code 804 (yes_no): 30,109 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 0 rows
- **INFO** `non_amount_code`: code 811 (yes_no): 30,109 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 0 rows
- **INFO** `non_amount_code`: code 834 (yes_no): 30,109 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 0 rows
- **INFO** `non_amount_code`: code 841 (yes_no_unverified): 30,109 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 0 rows
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,096,316; n_distinct_households=30109; note=item-grain rows are NOT summed; only distinct households are weighted
- **INFO** `csv_output`: parquet only: 1,144,136 rows exceed the Excel/CSV row limit (1,048,575)
- outputs: `cleaned\sec_8a.parquet`, `cleaned\sec_8a__item_totals_excluded.parquet`

### sec_9a.dta  (OK)
`sec_9a.dta`, grain: item

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 149,868 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 119,906/119,906 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 8
- **PASS** `uniqueness`: 119,906 rows unique on ['hhcode', 'code'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; code: int16->Int64
- **INFO** `household_count`: 29,981 distinct hhcode
- **INFO** `codebook`: 36 variables, 15 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 149,868 rows probed
- **INFO** `islamabad_flag`: 1,060 Islamabad rows; province==2 on 1,060 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `code`: excluded 29,962 rows (README totals [910]; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=39,999,509; n_distinct_households=29981; note=item-grain rows are NOT summed; only distinct households are weighted
- outputs: `cleaned\sec_9a.parquet`, `cleaned\sec_9a.csv`, `cleaned\sec_9a__item_totals_excluded.parquet`

### sec_9b.dta  (OK)
`sec_9b.dta`, grain: item

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 632,119 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 632,119/632,119 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 632,119 rows unique on ['hhcode', 'code'] (item, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `quarter_name`: quater -> quarter
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64; code: int16->Int64
- **INFO** `household_count`: 30,108 distinct hhcode
- **INFO** `codebook`: 8 variables, 29 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 250,000 rows probed (first rows only)
- **INFO** `islamabad_flag`: 4,452 Islamabad rows; province==2 on 4,452 of them (expected: Punjab coding)
- **INFO** `item_total_exclusion`: item column `code`: excluded 0 rows (README totals []; questionnaire header lines []; '*000' rule []); excluded rows saved to a sidecar file
- **INFO** `non_amount_code`: code 967 (coded_answer): 30,098 rows hold a non-rupee value; keep out of rupee sums; value outside allowed set in 0 rows
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,095,646; n_distinct_households=30108; note=item-grain rows are NOT summed; only distinct households are weighted
- outputs: `cleaned\sec_9b.parquet`, `cleaned\sec_9b.csv`

### section_info.dta  (OK)
`section_info.dta`, grain: household

- **PASS** `lfs_pointer`: real Stata file (not a Git LFS pointer)
- **PASS** `hhcode_formula`: hhcode == prcode*1000+hhno on all 30,123 checked rows; hhno<1000 asserted; backfilled 0 null hhcode cells
- **PASS** `weight_merge`: many-to-one on prcode (validate='m:1'); 30,123/30,123 rows matched (100.0000%); unmatched prcodes: 0 []; weight PSUs absent from this file: 0
- **PASS** `uniqueness`: 30,123 rows unique on ['hhcode'] (household, key readme)
- **PASS** `original_unchanged`: sha256 identical before and after the run
- **INFO** `string_cleaning`: no string changes needed
- **INFO** `id_dtypes`: prcode: int32->Int64; hhno: int16->Int64; hhcode: float64->Int64
- **INFO** `household_count`: 30,123 distinct hhcode
- **INFO** `codebook`: 9 variables, 13 value-label rows; label-set mapping: stata
- **INFO** `extended_missings`: none found in 30,123 rows probed
- **INFO** `islamabad_flag`: 212 Islamabad rows; province==2 on 212 of them (expected: Punjab coding)
- **INFO** `sentinel_replacements`: no sentinel rules configured for this file (values left raw)
- **INFO** `weighted_totals`: weighted_households_distinct_hhcode=40,115,426; n_distinct_households=30123
- outputs: `cleaned\section_info.parquet`, `cleaned\section_info.csv`
