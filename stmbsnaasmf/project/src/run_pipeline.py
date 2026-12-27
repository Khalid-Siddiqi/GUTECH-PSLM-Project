"""Run the full OSEMN analysis and write tables, figures, and metrics."""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow `python project/src/run_pipeline.py` from the dataset root.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "project") not in sys.path:
    sys.path.insert(0, str(ROOT / "project"))

from src.analysis import (  # noqa: E402
    draw_example_networks,
    explore,
    retrieve_similar,
    train_models,
    write_json,
)
from src.config import CLEAN, OUT, TAB, ensure_dirs  # noqa: E402
from src.features import build_household_table, build_person_table  # noqa: E402
from src.living_standards import analyse_living_standards, attach_living_standards  # noqa: E402


def main() -> None:
    ensure_dirs()
    print("Obtain + Scrub: building person and household tables...")
    person = build_person_table()
    hh, food_items, meta = build_household_table(person)
    hh = attach_living_standards(hh)
    person.to_parquet(TAB / "person_analysis.parquet", index=False)
    hh.to_parquet(TAB / "household_analysis.parquet", index=False)
    food_items.to_parquet(TAB / "food_items.parquet", index=False)
    print(json.dumps(meta, indent=2))

    print("Explore...")
    summary = explore(hh, person)

    print("Living standards, durables, and consumption ranks...")
    living = analyse_living_standards(hh, person)

    print("Social network analysis...")
    sna = draw_example_networks(person, hh, CLEAN / "plist_roster.parquet")

    print("Information retrieval...")
    retrieval = retrieve_similar(hh, food_items)

    print("Models + SHAP...")
    model = train_models(hh)

    payload = {
        "meta": meta,
        "explore": summary,
        "living": living,
        "sna": sna,
        "retrieval": retrieval,
        "model": model,
    }
    write_json(OUT / "metrics.json", payload)
    print("Wrote", OUT / "metrics.json")


if __name__ == "__main__":
    main()
