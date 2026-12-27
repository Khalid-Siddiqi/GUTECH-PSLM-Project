# hiespk: a reproducible toolkit for Pakistan's HIES/PSLM microdata

**Design document, v0.1 (Phase 0)** · Khalid Khurshid Siddiqui, Al Ghazali University · 28 November 2026
*Working name "hiespk"; the final name is decision 1 in section 9.*

---

## 1. Summary

We propose an open-source Python package that turns the raw microdata of any round of Pakistan's Household Integrated Economic Survey (HIES) and PSLM into consistent, documented household files. It will also produce standard indicators (household size, consumption, income, poverty and class shares, durable ownership) in a way that **anyone can re-run and verify**, now and in ten years' time.

The package treats changes in the questionnaire as the normal case. Questions are renumbered, durables are added (smartphones, solar panels) and recall periods change. The design keeps **knowledge about each round** (where each item is in that round's files) separate from **code** (how to process any round). Adding a future round then means writing one specification file, with no change to the code.

Phase 0 (foundation) is complete for HIES 2024-25 (section 8). **We ask you to review the design and take the decisions in section 9** before Phase 1 begins.

## 2. The problem

- **Every study starts from scratch.** Each researcher writes their own code to merge the 20+ files of a round, convert recall periods, and decide what counts as income. The choices are rarely documented, so results cannot be compared or checked.
- **Questionnaires change between rounds.** Item codes, sections and questions differ. A 2024-25 script does not run on 2018-19 data, and differences in definitions are easily mixed up in trend analysis.
- **Results are hard to verify.** Without a record of the data release, the definitions and the conversion rates used (PPP, CPI), a published number cannot be reproduced.
- **No Python tool exists.** We found only an R package (PSLM2015) that ships ready-made 2014-15 tables. Nothing processes the raw files of all rounds.

## 3. Goals and non-goals

**Goals**
1. Process the raw files of any HIES/PSLM round into a household file and a person file, with the same variable names and definitions in every round.
2. Make every result **verifiable**: reproduce official PBS figures, and record exactly what data, definitions and parameters were used.
3. Make change over time **explicit**: for each indicator and round, state whether it is available and how comparable it is.
4. Use the **household as the default unit of analysis**, weighted by the household weight. Population figures (weight × household size) are given only on explicit request.
5. Stay usable for ten years or more: plain-text knowledge files, few dependencies, documented formats.

**Non-goals**
- Distributing microdata. PBS terms apply; users download the data themselves.
- Replacing PBS's official statistics. The package reproduces and extends them, and documents any difference.
- Covering every PBS survey from the start. The design allows the Labour Force Survey and others later (decision 2).

## 4. Design

### 4.1 Three kinds of knowledge, kept apart from the code

| Component | What it holds | Changes when … |
|---|---|---|
| **Concept dictionary** (`concepts.yaml`) | Each indicator defined once, in words, independent of any round: e.g. `cons.total`, `income.remit_abroad`, `asset.car`, `digital.laptop`. Currently 56 concepts | a new indicator is needed |
| **Round specifications** (`rounds/<round>.yaml`) | For one round: which file, variable, item code and recall period gives each concept | a new round is released |
| **Parameters and benchmarks** (CSV) | PPP factors and CPI with their sources; official PBS figures each round must reproduce | new price data or reports appear |

The code reads these files and applies the same processing to every round.

### 4.2 How a round specification works

Each concept in a round is sourced in one of eight standard ways:

| Source type | Meaning | Example (HIES 2024-25) |
|---|---|---|
| `column` | a variable in a household file | internet facility: `s5m1q111a = 1` |
| `derive` | computed from another concept | stratum = first 3 digits of the PSU code |
| `count_persons` | number of members meeting a condition | household size = members with `s1aq10 = 1` |
| `any_person` | at least one member meets a condition | smartphone: any member with `s2cq02 ∈ {2, 3}` |
| `item_count` | household owns more than 0 of an item | car: Section 7, item 730 |
| `item_sum` | sum of an amount over listed items | remittances from abroad: Section 8A, items 805–808 |
| `sum_of` | several item sums added together | rent from land, business assets and farm equipment |
| `module` | a structured block with its own rules | consumption (Section 6A), work income (Section 1B) |

For example, the consumption module records the recall period of each item (14 days, one month or one year) as rules in the specification, not in code. A test confirms that these rules classify **every** item code exactly as our original 2024-25 analysis did.

### 4.3 Handling change over time

From the round specifications, the package builds a **crosswalk**: one row per concept, one column per round. Each cell says how the concept is available in that round:

| Status | Meaning |
|---|---|
| reference / available | measured as defined |
| comparable | measured slightly differently, but comparable over time |
| approximate | measured differently (a note explains how); use trends with caution |
| derived | computed from other available concepts |
| not available | not asked in that round |

Durables are the main example. A car can be compared across all rounds, while smartphones and solar panels exist only in recent rounds. In 2024-25, internet at home is effectively smartphone ownership (99.9% of households agree), and this is recorded as a note. When a user requests a trend, the package carries these flags forward instead of silently mixing definitions.

## 5. Verification and reproducibility

1. **Benchmarks.** Each round lists official figures from the PBS report, with table and page references, and a tolerance. A round counts as *verified* only when a build reproduces them.
2. **Run manifest.** Every run saves a record of the package version, a checksum of the round specification, the parameters, and a SHA-256 checksum of each raw file. Two researchers can confirm they used the same data release and definitions.
3. **Design-based standard errors.** Estimates will use the strata and PSUs, so readers can judge whether a difference is real.
4. **Automated tests without real data.** Microdata cannot be published, so the tests use the specifications themselves and, from Phase 1, synthetic files with the same structure. They run on every change.
5. **Parameters with sources.** PPP and CPI values are never typed into analysis code. The project standard is 2023 PPP dollars ($1 = Rs 67.96 at 2024-25 prices), and the 2011 base is kept only to replicate earlier work such as the KIDE fact sheets.

## 6. Structure and use

```
hiespk/
  DESIGN.md                    this document
  pyproject.toml               package definition
  src/hiespk/
    data/concepts.yaml         concept dictionary
    data/rounds/*.yaml         one specification per round
    data/parameters/ppp_cpi.csv
    data/benchmarks/benchmarks.csv
    specs.py                   load and validate the knowledge files; crosswalk
    check.py                   check a specification against raw files; run manifest
    __main__.py                command line
  tests/                       automated tests (no microdata needed)
```

Planned modules for later phases: `build` (household, person and item files), `measures` (consumption and income totals, per person or per adult equivalent, CPI/PPP conversion), `analysis` (weighted shares and means with standard errors, poverty, inequality, classes, ownership), `compare` (trends with comparability flags), `explore` (automatic codebook and data-quality profile), `report` (charts and fact sheets).

Phase 0 commands:

```
python -m hiespk validate                                   # check every round specification
python -m hiespk check hies_2024_25 --data "<folder of .dta files>" --manifest run.json
python -m hiespk crosswalk                                  # concept x round availability
```

## 7. Roadmap

| Phase | Goal | Finished when |
|---|---|---|
| **0. Foundation** ✔ | Concept dictionary, specification format, 2024-25 specification, validator, data checker | 2024-25 specification passes against the raw files (section 8) |
| **1. One round end to end** | Build household and person files for 2024-25 through the package; reproduce our existing results | Class infographic and methodology PDF regenerated by the package; PBS benchmarks pass |
| **2. Test the design** | Add HIES 2018-19 and 2015-16 | A new round needs only a specification file, no code changes; durables crosswalk filled |
| **3. Full history** | All rounds from 2004-05; PSLM district-level rounds | Trend tables with comparability flags |
| **4. Release 1.0** | Documentation, tutorials, citable DOI (Zenodo), software paper (e.g. *Journal of Open Source Software*) | Others can install, use and cite it |
| **5. Sustain** | "How to add a round" guide, more maintainers | The next HIES round is added by someone outside the team |

Phases 2 and 3 need the older rounds downloaded from PBS; the list is in `Khalid's Work/2_mac_infographic/README.md`.

## 8. Phase 0: what is done

- **Concept dictionary v0:** 56 concepts covering sample design and geography (province, division, urban/rural), household members, consumption (cash and in kind, imputed rent, COICOP), income (work by type, pensions, remittances, BISP, assistance, zakat, rent, profit, in kind, full), 15 durables and 6 digital-access items.
- **HIES 2024-25 specification**, written from the rules of our existing household master file.
- **Validator** for specification errors, and a **data checker** that compares a specification with the raw files.
- **Parameters** (2023 and 2011 PPP; CPI 2010–2025) and **benchmarks** (9 PBS figures: household size, income and consumption, each for all / urban / rural).
- **11 automated tests**, all passing. One confirms that the consumption recall rules match the original analysis for every item code from 10,000 to 199,999.

**Check against the real 2024-25 data:** passed. All 13 raw files are present; every variable and expected code exists; 30,123 households as expected; all 285 consumption items assigned a recall period.

**Benchmarks today** (pre-package household file, to be reproduced and reconciled in Phase 1):

| PBS figure | PBS | Ours | Difference |
|---|---:|---:|---:|
| Household size (all / urban / rural) | 5.98 / 5.69 / 6.18 | 5.98 / 5.69 / 6.18 | none |
| Monthly income (all) | Rs 82,179 | Rs 84,057 | +2.3% |
| Monthly consumption (all) | Rs 79,150 | Rs 81,351 | +2.8% |

The income and consumption gaps are small but systematic. Phase 1 will trace them to definitions: for example, how PBS treats durable purchases, zakat and some transfers.

## 9. Decisions requested

1. **Name and ownership.** Final package name, and whether the repository belongs to the university or research group rather than a personal account. Organisational ownership is recommended, so the project outlives individual members.
2. **Scope.** HIES/PSLM only for version 1.0 (recommended), or other PBS surveys such as the LFS as well?
3. **Standard definitions.** For consumption and income totals: follow PBS's published definitions, a World Bank standard, or offer both? In particular, should **zakat** be part of household income (PBS includes it; our current work does not)?
4. **Publication.** When the code can be made public, and under which license. We propose MIT or Apache-2.0 for the code and CC-BY-4.0 for the documentation.
5. **Data access.** Who requests the older HIES/PSLM rounds from PBS, and under what terms they may be used in testing.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Older rounds are documented poorly or not at all | Start with the best-documented rounds (2018-19, 2015-16); record uncertainty as "approximate" in the crosswalk |
| PBS re-releases data with changes | File checksums in every run manifest reveal a different release |
| Definitions differ from PBS's | Benchmarks make every difference visible and documented |
| The project depends on one person | Plain-text specifications, a contributor guide, organisational ownership |
| Microdata licensing | No data in the package; tests use specifications and synthetic data |
