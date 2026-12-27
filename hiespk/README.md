# hiespk (working name)

Reproducible processing of Pakistan's HIES/PSLM household survey microdata. **Status: Phase 0 (foundation).** See [DESIGN.md](DESIGN.md) for the full design, roadmap and open decisions.

The package keeps knowledge about each survey round (where every item is in that round's raw files) in plain-text specification files, separate from the code, so a new round needs a new specification and not new code. No survey data is included; download the microdata from PBS.

## Phase 0: what it can do

From this folder (no installation needed):

```
set PYTHONPATH=src                    (Windows cmd; in Git Bash: export PYTHONPATH=src)
python -m hiespk concepts             list the 56 concepts
python -m hiespk validate             check every round specification for errors
python -m hiespk check hies_2024_25 --data "../HIES 2024_2025/Stata data" --manifest run.json
python -m hiespk crosswalk            which concepts each round has
python -m unittest discover -s tests -v
```

Or install it with `pip install -e .` and use `hiespk` in place of `python -m hiespk`.

Needs Python 3.10+, pandas and PyYAML.

| File | What it is |
|---|---|
| `src/hiespk/data/concepts.yaml` | Concept dictionary: every indicator defined once |
| `src/hiespk/data/rounds/hies_2024_25.yaml` | Where each concept is in HIES 2024-25 |
| `src/hiespk/data/parameters/ppp_cpi.csv` | PPP and CPI values with sources |
| `src/hiespk/data/benchmarks/benchmarks.csv` | Official PBS figures each build must reproduce |
| `src/hiespk/specs.py` | Load and validate specifications; crosswalk |
| `src/hiespk/check.py` | Check a specification against raw files; run manifest with file checksums |
| `tests/test_specs.py` | Tests (no microdata needed) |
