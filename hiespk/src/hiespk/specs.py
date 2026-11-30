"""Load and validate the package's knowledge files: the concept dictionary and the round specifications.

Nothing here reads survey data. `check.py` compares a specification with a round's raw files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import pandas as pd
import yaml

SCHEMA_VERSION = "0.1"

# Each source type and the keys it must have. This is the whole vocabulary a round specification may use;
# adding a type means adding it here, documenting it in DESIGN.md (section 4) and implementing it in the builder.
SOURCE_TYPES: dict[str, set[str]] = {
    "column": {"file", "var"},
    "derive": {"from", "op"},
    "count_persons": {"where"},
    "any_person": {"file", "var", "codes"},
    "item_count": {"file", "item_var", "items", "var"},
    "item_sum": {"file", "item_var", "items", "var", "period"},
    "sum_of": {"parts", "period"},
    "module": {"module"},
}
DERIVE_OPS = {"floor_div", "floor_div_mod"}
PERIODS = {"year": 1 / 12, "month": 1.0}
DAYS_PER_MONTH = 365 / 12


def _data(*parts: str):
    return resources.files("hiespk").joinpath("data", *parts)


# ----------------------------------------------------------------------------------------------- loading
def load_concepts() -> dict[str, dict]:
    """The concept dictionary as {concept id: entry}."""
    doc = yaml.safe_load(_data("concepts.yaml").read_text(encoding="utf-8"))
    ids = [c["id"] for c in doc["concepts"]]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"concept ids used more than once: {dupes}")
    return {c["id"]: c for c in doc["concepts"]}


def list_rounds() -> list[str]:
    """Ids of the rounds that have a specification, oldest first."""
    return sorted(p.name[:-5] for p in _data("rounds").iterdir() if p.name.endswith(".yaml"))


def round_spec_path(round_id: str) -> Path:
    return Path(str(_data("rounds", f"{round_id}.yaml")))


def load_round(round_id_or_path: str | Path) -> dict:
    """A round specification, by id (e.g. 'hies_2024_25') or by path to a YAML file."""
    p = Path(round_id_or_path)
    if not p.suffix:
        p = round_spec_path(str(round_id_or_path))
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def load_parameters() -> pd.DataFrame:
    """PPP factors, CPI and other conversion parameters, each with its source."""
    return pd.read_csv(Path(str(_data("parameters", "ppp_cpi.csv"))), comment="#")


def load_benchmarks() -> pd.DataFrame:
    """Official published figures that a build of each round must reproduce."""
    return pd.read_csv(Path(str(_data("benchmarks", "benchmarks.csv"))), comment="#")


# ----------------------------------------------------------------------------------------------- validation
def validate_round(spec: dict, concepts: dict[str, dict] | None = None) -> list[str]:
    """Problems with a round specification (an empty list means it is valid). Does not need the data."""
    concepts = concepts or load_concepts()
    problems: list[str] = []
    if str(spec.get("schema_version")) != SCHEMA_VERSION:
        problems.append(f"schema_version is {spec.get('schema_version')!r}, expected {SCHEMA_VERSION!r}")
    for key in ("round", "ids", "concepts"):
        if key not in spec:
            problems.append(f"missing top-level section {key!r}")
    if problems:
        return problems

    defined = spec["concepts"]
    modules = spec.get("modules", {})
    for cid, src in defined.items():
        where = f"concepts.{cid}"
        if cid not in concepts:
            problems.append(f"{where}: not in the concept dictionary")
            continue
        stype = src.get("source")
        if stype not in SOURCE_TYPES:
            problems.append(f"{where}: unknown source type {stype!r}")
            continue
        missing = SOURCE_TYPES[stype] - set(src)
        if missing:
            problems.append(f"{where}: source {stype!r} needs {sorted(missing)}")
        if "period" in src and src["period"] not in PERIODS:
            problems.append(f"{where}: period must be one of {sorted(PERIODS)}")
        if stype == "derive":
            if src.get("from") not in defined:
                problems.append(f"{where}: derives from {src.get('from')!r}, which this round does not define")
            if src.get("op") not in DERIVE_OPS:
                problems.append(f"{where}: unknown derive op {src.get('op')!r}")
        if stype == "count_persons":
            target = concepts.get(src.get("where"), {})
            if src.get("where") not in defined or target.get("level") != "person" or target.get("type") != "binary":
                problems.append(f"{where}: 'where' must be a person-level binary concept defined in this round")
        if stype == "module" and src.get("module") not in modules:
            problems.append(f"{where}: module {src.get('module')!r} is not defined under modules")
        if stype == "sum_of":
            for i, part in enumerate(src.get("parts", [])):
                lack = {"file", "item_var", "items", "var"} - set(part)
                if lack:
                    problems.append(f"{where}.parts[{i}]: needs {sorted(lack)}")

    if "consumption" in modules:
        rules = modules["consumption"].get("recall", [])
        if not rules or rules[-1].get("match") != "default":
            problems.append("modules.consumption.recall: the last rule must have match: default")
        for r in rules:
            if ("days" in r) == ("months" in r):
                problems.append(f"modules.consumption.recall part {r.get('part')}: give exactly one of days or months")
    return problems


# ----------------------------------------------------------------------------------------------- consumption recall rules
def per_month(rule: dict) -> float:
    """Factor that turns an amount reported over the rule's recall period into a monthly amount."""
    return DAYS_PER_MONTH / rule["days"] if "days" in rule else 1 / rule["months"]


def _matches(code: int, match) -> bool:
    if match == "default":
        return True
    return (code // 100 in match.get("div100", ()) or code // 1000 in match.get("div1000", ())
            or code in match.get("codes", ()) or any(lo <= code <= hi for lo, hi in match.get("ranges", ())))


def recall_rule(code: int, rules: list[dict]) -> dict:
    """The first recall rule that matches a consumption item code."""
    for r in rules:
        if _matches(int(code), r["match"]):
            return r
    raise ValueError(f"no recall rule matches item {code}")


# ----------------------------------------------------------------------------------------------- references to raw data
@dataclass
class Ref:
    """One place where a specification points into a raw file."""
    file: str
    var: str
    where: str                                   # where in the spec it comes from
    codes: list = field(default_factory=list)    # values the spec expects this variable to take (may be empty)


def references(spec: dict) -> list[Ref]:
    """Every (file, variable, expected codes) the specification relies on, so it can be checked against the data."""
    refs: list[Ref] = []

    def add(file, var, where, codes=()):
        refs.append(Ref(file, var, where, sorted(set(codes))))

    def from_item_source(d, where):
        add(d["file"], d["item_var"], where, d.get("items", ()))
        add(d["file"], d["var"], where)

    for cid, src in spec["concepts"].items():
        w = f"concepts.{cid}"
        t = src.get("source")
        if t in ("column", "any_person"):
            add(src["file"], src["var"], w, src.get("codes", ()))
            if "join_on" in src:
                add(src["file"], src["join_on"], w)
        elif t in ("item_count", "item_sum"):
            from_item_source(src, w)
        elif t == "sum_of":
            for i, part in enumerate(src["parts"]):
                from_item_source(part, f"{w}.parts[{i}]")

    for name, mod in spec.get("modules", {}).items():
        w = f"modules.{name}"
        f = mod["file"]
        if "item_var" in mod:
            add(f, mod["item_var"], w, mod.get("imputed_rent_items", ()))
        for var in mod.get("vars", {}).values():
            add(f, var, w)
        for s in mod.get("status", {}).values():
            add(f, s["var"], w, [c for g in s["groups"].values() for c in g])
    return refs


def files_used(spec: dict) -> list[str]:
    return sorted({r.file for r in references(spec)})


# ----------------------------------------------------------------------------------------------- crosswalk
def crosswalk(round_ids: list[str] | None = None) -> pd.DataFrame:
    """Concept x round table: how each concept is sourced in each round, or 'not available'.

    The status comes from an optional `comparability:` entry on the concept in the round spec
    (reference / comparable / approximate); concepts a round does not define are 'not available'.
    """
    concepts = load_concepts()
    round_ids = round_ids or list_rounds()
    specs = {rid: load_round(rid)["concepts"] for rid in round_ids}
    rows = []
    for cid, c in concepts.items():
        row = {"concept": cid, "label": c["label"]}
        for rid in round_ids:
            src = specs[rid].get(cid)
            if src is not None:
                comp = src.get("comparability", {})
                row[rid] = comp.get("status", "available") + (f" ({comp['note']})" if comp.get("note") else "")
            elif c.get("derived"):
                # a derived concept is available when every concept in its formula is
                inputs = [t for t in c["derived"].replace("+", " ").split() if t in concepts]
                missing = [t for t in inputs if t not in specs[rid]]
                row[rid] = "derived" if not missing else f"not available (missing {', '.join(missing)})"
            else:
                row[rid] = "not available"
        rows.append(row)
    return pd.DataFrame(rows)
