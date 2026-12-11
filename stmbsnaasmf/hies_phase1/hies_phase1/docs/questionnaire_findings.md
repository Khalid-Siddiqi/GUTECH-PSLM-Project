# What the questionnaires say, and what Phase 1 does with it

## 0. First real run (Dec 2026): what it confirmed and what it corrected

All 26 files ran with 0 failures. Raw row and household counts match the README for **every** file; `hhcode = prcode*1000+hhno` holds on every row;
weights merge 100% (weighted households 40.1 million, as the README says); no Stata extended missings; every Islamabad row has `province == 2`.

| Questionnaire reading | Real data |
|---|---|
| Roster spouse id uses only 99 (no 98) | **Confirmed**: 98 appears 0 times in `s1aq07` |
| 8A codes 804/811/834/841 are yes/no flags | **Confirmed**: all values in {1,2}, including 841 |
| `s11a x s11b = s11c` | **Confirmed**: 98.7% of rows (README: ~99%) |
| Part A food headers end in `00`, so the README `*000` rule would miss them | **Did not matter in this drop**: header lines and page totals are not present as rows. Only the README section totals 1000/2000/4000/5000/6000 were excluded (143,709 rows) and no undocumented `x00` codes remain anywhere. The header list stays as a harmless safeguard. |
| 8A relationship code 810/840 in 1-12 | 4 of 30,108 rows hold 0 (kept, recorded as a reviewed exception) |
| `sec_11ab` unique on (hhcode, sheetno, code) | **Wrong**: 7,823 duplicated keys. The file has an `idc` column, so `sheetno` restarts per person; key changed to (hhcode, idc, sheetno, code) and must be re-checked |

New facts the real value labels gave: the file's own labels name the DK codes (section 1); `s4bq08` is the 4B child-id column with 98 = died / 99 = not a member.

Sources: Male and Female questionnaires HIES 2024-25 (PDFs) + project README. "Verified" below means
*read in the questionnaire/README*; nothing here has been checked against the real `.dta` files yet. The pipeline
checks several of these claims against the data at run time and reports disagreements (see "Run-time checks").

## 1. Which codes are really "missing", which are information

| Where | Code(s) | Meaning in the questionnaire | Phase 1 treatment |
|---|---|---|---|
| FIES `q1`-`q8` (5M4) | 98 / 99 | Don't know / Refused (the only block with a printed 98/99 DK scale) | **-> NA** via `sentinels.yaml`; original kept in `<col>__sentinel` |
| Roster age `s1aq51` | 99 | **Age 100 or greater** (a real value, top-coded), *not* don't-know | kept raw, counted |
| Roster DOB `s1aq52-54` | 0 | Day/month/year **unknown** ("write 00") | kept raw, counted |
| Roster spouse `s1aq07` | 99 | Spouse not in the roster. 98 is not documented for spouse | kept raw, counted (a 98 count here is an anomaly) |
| Roster father/mother `s1aq08/09` | 98 / 99 | Not alive / not in the roster | kept raw, counted; never join to `idc` |
| 4B maternity history `s4bq08` | 98 / 99 | Child died / child not a household member | kept raw, counted (`structural_codes`) |
| 5M3 Q4 waste payment; Sections 7-11 "None" boxes | 0 / "00" | A real zero ("if nothing note 00"; "cross the None box if amount is 0") | untouched: **never treat zero as missing** |
| 8A codes 803/833, 809/839, 810/840 | n/a | district / country / relationship **codes**, not rupees (README) | profiled, kept out of rupee sums |
| 8A codes 804, 811, 834 (+841 uncertain) | 1 / 2 | printed with "Yes = 1, No = 2" in the questionnaire (**not in README**) | profiled; run-time check that `c02` is in {1,2} |
| 9B code 967 | 1 / 2 | loan purpose (1 = household expenditure, 2 = other) | profiled |
| 10A codes 101-114 | mixed | yes/no (101, 103, 106), acres (102, 104, 109-112), rupees (others) | counted by kind |
| 10B code 196 / 11 codes 292, 293 | | yes/no; yes/no; percent | counted by kind |

### Decisions taken on the don't-know codes (after seeing the real value labels)
**Turned into missing (11 rules, `sentinels.yaml`)**: yes/no/DK questions (`s3bq02, s3cq08, s3cq13, s4aq03, s4cq09, s4dq07, s5m2q04, s5m2q06, s5m2q09`, code 3) and
numeric fields where 99 is labelled dk (`s3bq06`, `s4dq14`). The original code is kept in `<col>__sentinel`.
**Kept raw (`dk_decisions.yaml`)**: "don't know" as one option in a category list (distance bands, who installed ..., 9 columns) and real reasons
("don't know what internet is", reasons a child was not immunised, ...).

### Original reading of the questionnaires (before the real labels were available)
These DK codes differ question by question (3, 4, 5, 6, 7, 08, 10, 22, 99), so no single rule is valid. They were
**not** nulled blindly. `qc/dk_label_candidates.csv` lists every (file, column, code) whose Stata value label mentions
don't-know/refused and whether a rule exists. You decide per column; DK can be a missing marker or a real answer.
Seen in the questionnaires (question numbers are approximate where the PDF table layout is ambiguous):

- 3C (malaria / hepatitis / TB): `DK = 3` on yes/no/DK items (hepatitis, TB-curable); category 08 (TB transmission), 10 (symptoms)
- 3B immunisation (Female): `DK = 3` (ever immunised), `all DK = 99` (event date), `Don't know = 10` (place), `= 6` (distance)
- 4A pregnancy history `DK = 3`; 4C family planning `D.K = 3`, `Don't know = 6`/`22`; 4D `DK = 3` and `D.K. = 99` (visit / injection counts)
- 5M1 Q2 `= 4`; 5M2 `Q2 = 5, Q4 = 3, Q5 = 7, Q6 = 3, Q9 = 3, Q12 = 6`; 5M3 Q3 `= 5`
- 1B Q14 "Don't know about digital platforms = 4" is a substantive answer, not a missing marker.

## 2. Item files

**Section 6 headers (changes behaviour).** Questionnaire group-header lines carry no data cells. Part A (food) headers are
**5-digit codes ending in `00`** (11100, 11200 ... 12200), and 45200 / 56200 also end in `00`, so the README rule "ending in 000" alone
would **not** remove them. `item_totals.yaml` now lists all 38 header lines (`header_codes`) in addition to the README `*000` rule and the
README total codes; anything else that is a multiple of 100 is still *flagged*, not dropped.
Part B prints `110000` on four sub-header lines (a questionnaire typo; the items are 110001-110021).

**Recall periods** (Male balance sheet, p.30): Part A fortnightly (x26), B monthly (x12), C monthly (x12), D yearly, E yearly.
Part A/B live in the *Female* questionnaire, C/D/E in the *Male* one. Parts D/E have no quantity columns, only values 1-4.
10B production items 166-175 carry a per-row period flag (month = 1, year = 2), so recall mixes inside a section.
**Phase 1 annualises nothing.**

**Totals confirmed:** 700; 800/850; 910; 135/150; 165/180/195; 220/230/250/265/285; 1000-1003, 2000-2003, 4000, 5000-5004, 6000.
Section 9B has no total rows. 11: `s11a x s11b = s11c` (average monthly amount x months = total) is now a QC check.

## 3. Universes: who is in which file (matters for row counts and eligibility)

Male questionnaire: males 10+ (employment, education, ICT, 3C health). Female questionnaire: females 10+ for employment, education for females
**and all children 3+**, ICT **5+**, 3B children under 5 (3A not read), 4A-4E women 15-49 (4B/4D ever married, 4C currently married). Household-level sections
(5, 6, 7-11, 3D out-of-pocket) appear once per household. So a person missing from a file is usually *not eligible*, not non-response.

## 4. Skip patterns (documented, deliberately NOT implemented)

Blanks that follow a skip are left as missing, never zero-filled, and Phase 1 builds no eligibility logic. Examples printed on the forms:
1B Q2 codes 11-18 (student, housekeeping, retired ...) skip Q3-Q12; education Q7-Q11 only if currently attending, Q3-Q6 by age/enrolment;
ICT Q10-12 only if Q9 = 15 (online purchases), Q14 only if no internet use; 5M2 Q1 codes 1-7 jump to Q5, Q7 = No skips Q8, toilet codes
route Q12-14; 5M3 Q1 codes 3-7 skip Q4 and code 7 skips Q3; 4C Q1 = 3 in every column skips to Q11.

## 5. Run-time checks added because of this reading

- `non_amount_code` (per item file): rows per non-rupee code; WARN if a yes/no or coded value falls outside the printed set (8A, 9B).
- `consistency_s11a*s11b=s11c`: mismatch share; WARN above 5%. Rows are never changed.
- `item_total_exclusion`: separates README totals / questionnaire headers / `*000` rule; `qc/item_code_audit__*.csv` has a status per code.
- `dk_label_candidates` (run level) as described in section 1.

## 6. Coverage of this reading, and what is still unknown

Read closely: all of the Male questionnaire; Female Sections 3B, 3C, 4A-4E and 6A/6B. **Only skimmed (searched for DK/98/99 codes, not read line by line):**
Female 1B, 2 (education), 2C (ICT), 3A (diarrhoea) and 3D; I assumed the same structure as the male forms. The 3A statement in section 3 above is therefore
not confirmed.

Still unknown without the data:

Column names for 3A/3B/3C/4A/4B/4D question columns, and 4B's child-ID column; which of 10B's `s10c1-s10c6` is which questionnaire column
(A-F); whether the data really contains rows for header lines; whether 841 is a flag or an amount (the run-time check will say).
