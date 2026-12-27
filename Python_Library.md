
# Project: PBS Survey Analysis

You are helping me create an independent, open-source Python library called **pbs-survey-analysis**.

## 1. Project vision

The purpose of this library is to provide reusable Python tools for analysing household and socioeconomic survey datasets published by the Pakistan Bureau of Statistics (PBS).

The long-term goal is to support multiple Pakistani surveys, including:

- Household Integrated Economic Survey (HIES)
- Pakistan Social and Living Standards Measurement Survey (PSLM)
- Other relevant PBS household surveys in the future.

This is a community-developed, independent project. It must not claim to be an official PBS product or be endorsed by PBS.

I am the original creator and maintainer of this library.

## 2. Important: Existing repository

I already have an existing GitHub repository containing my ongoing HIES research and analysis.

Before doing anything:

1. Identify the current working directory.
2. Identify the existing Git repository root using Git.
3. Inspect its structure to understand where the existing research work is stored.
4. Do not modify, delete, rename, move or overwrite any existing research files.
5. Do not initialise a new Git repository inside the existing repository.

Create the new project as a separate sibling directory alongside the existing repository.

The new directory should be named:

`pbs-survey-analysis`

It must have its own independent Git repository and development history.

Check whether this directory already exists before creating it. Never overwrite existing files.

## 3. Initial release scope: v0.1.0

I do not want to build a huge library initially.

The first release should focus on one useful statistical functionality:

**Weighted household consumption quintile classification.**

The objective is to enable researchers to classify households into five consumption groups using household consumption information and survey weights.

The first implementation should eventually support:

- Identifying the consumption welfare variable.
- Identifying the household survey weight variable.
- Calculating weighted consumption quintile thresholds.
- Assigning households to the corresponding quintiles.
- Calculating the weighted percentage of households in each quintile.
- Returning a clear summary that researchers can use in their analysis.

Keep the analytical function reusable rather than hardcoding HIES column names.

## 4. Statistical correctness

This is an important requirement.

Do not invent HIES variable names, sampling weights, PPP conversion rates, socioeconomic class boundaries or consumption definitions.

Before implementing the statistical function:

1. Inspect the existing HIES research code and available documentation.
2. Identify the relevant consumption and household weight variables if documented.
3. Identify how the existing research calculates household consumption.
4. Document all assumptions.

Use survey weights appropriately when calculating weighted quantiles and population-representative distributions.

Keep household-level and individual-level welfare distributions distinct.

Do not automatically multiply household weights by household size unless the intended estimand requires it.

Do not combine household income sources with household consumption expenditure. These are separate analytical concepts.

Do not introduce arbitrary PPP thresholds or label quintiles as internationally defined social classes.

PPP-based classification can be introduced in a future release once the reference PPP conversion, reference year and classification thresholds are explicitly established.

## 5. Technical requirements

Use a simple, conventional Python package structure.

Prefer:

- Python
- Pandas
- NumPy
- pytest for testing
- pyproject.toml for packaging

Use a src-based package layout.

The package should use:

`pbs_survey_analysis`

as its Python import name.

Keep dependencies minimal. Do not add unnecessary libraries or complicated frameworks.

Write readable Python code with:

- Type hints
- Clear function names
- Docstrings
- Basic input validation
- Meaningful error messages
- Unit tests

Do not overengineer the project.

## 6. Initial project structure

Create a suitable structure, such as:

pbs-survey-analysis/
│
├── README.md
├── LICENSE
├── CITATION.cff
├── pyproject.toml
├── .gitignore
│
├── src/
│   └── pbs_survey_analysis/
│       ├── __init__.py
│       └── consumption.py
│
├── tests/
│   └── test_consumption.py
│
└── examples/
    └── basic_usage.py

You may suggest minor improvements to this structure, but keep it simple.

## 7. Documentation

The README should explain:

- What PBS Survey Analysis is.
- Why this library exists.
- Who can use it.
- Installation instructions.
- Basic usage examples.
- Initial functionality.
- Statistical methodology and assumptions.
- Contribution guidelines.
- Project limitations.

Include an appropriate MIT License with my authorship details left as placeholders if they are not available.

Add a CITATION.cff file so academic researchers can cite the software.

## 8. Testing

Use synthetic example data for testing.

Do not copy, commit, publish or redistribute actual PBS microdata.

Test important situations, including:

- Valid household data.
- Missing consumption values.
- Missing weights.
- Zero or negative weights.
- Duplicate consumption values.
- Invalid input columns.
- Weighted quintile calculations.
- Weighted distribution percentages.

Verify that the weighted percentages sum to approximately 100%.

## 9. Development principles

I am a beginner in Python package development, although I have experience with Python, Pandas, NumPy and machine learning.

I want to learn how professional open-source Python packages are developed.

Therefore:

- Keep the implementation simple.
- Explain important architectural decisions.
- Avoid unnecessary abstractions.
- Do not generate hundreds of lines of code without explanation.
- Follow standard Python packaging practices.
- Prefer readable code over clever code.

Do not implement future features prematurely.

## 10. GitHub and publishing

Prepare the project for eventual publication on:

1. GitHub as a public repository.
2. PyPI as an installable Python package.

However, do not publish anything, create remote repositories, push code or release a PyPI package without my explicit approval.

Initially, prepare the local project, run its tests and provide instructions for publishing.

## 11. Your first task

Do not immediately start writing code.

First:

1. Inspect my existing repository.
2. Identify its Git root.
3. Propose the location of the new sibling repository.
4. Explain the proposed package structure.
5. Explain how the first weighted consumption quintile function will work.
6. Identify any unresolved statistical assumptions.

Then scaffold the new independent project without disturbing my existing research work.

Our target is a small, working, documented and testable first release: **pbs-survey-analysis v0.1.0**.
