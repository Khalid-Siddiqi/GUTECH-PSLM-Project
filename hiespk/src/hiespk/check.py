"""Check a round specification against the raw files of that round, and write a run manifest.

The check answers: does every file the spec names exist, does every variable exist, do the expected codes occur,
and is the sample the expected size? It also records a SHA-256 checksum of each raw file, so anyone can tell whether
they hold exactly the same data release.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

import pandas as pd

from . import __version__
from .specs import load_round, references, round_spec_path, recall_rule, validate_round


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def _variables(path: Path) -> set[str]:
    """Variable names of a Stata file, read from its header only."""
    with pd.read_stata(path, iterator=True) as r:
        return set(r.variable_labels())


def check_round(round_id: str, data_dir: str | Path) -> dict:
    """Compare a round specification with the round's raw files. Returns a report (see `summary`)."""
    data_dir = Path(data_dir)
    spec = load_round(round_id)
    report = {
        "round": round_id,
        "package_version": __version__,
        "spec_sha256": sha256(round_spec_path(round_id)),
        "checked_at": dt.datetime.now().isoformat(timespec="seconds"),
        "data_dir": str(data_dir),
        "spec_problems": validate_round(spec),
        "files": {},
        "errors": [],
        "warnings": [],
        "info": [],
    }
    refs = references(spec)
    hh_var = spec["ids"]["household"]
    join_files = {src["file"] for src in spec["concepts"].values() if "join_on" in src}

    by_file: dict[str, list] = {}
    for r in refs:
        by_file.setdefault(r.file, []).append(r)

    for fname, frefs in sorted(by_file.items()):
        path = data_dir / fname
        if not path.exists():
            report["errors"].append(f"{fname}: file not found (needed by {sorted({r.where for r in frefs})})")
            continue
        have = _variables(path)
        needed = sorted({r.var for r in frefs} | ({hh_var} if fname not in join_files else set()))
        values = pd.read_stata(path, columns=[v for v in needed if v in have], convert_categoricals=False)
        report["files"][fname] = {"sha256": sha256(path), "rows": len(values), "variables": len(have)}
        for v in needed:
            if v not in have:
                report["errors"].append(f"{fname}: variable {v!r} not found")
        for r in frefs:
            if r.codes and r.var in have:
                present = set(pd.to_numeric(values[r.var], errors="coerce").dropna().astype("int64"))
                absent = [c for c in r.codes if c not in present]
                if absent:
                    report["warnings"].append(f"{fname}.{r.var}: codes {absent} never occur in the data ({r.where})")

    # sample size
    exp = spec["round"].get("expected_households")
    info_file = spec["concepts"]["hh.id"]["file"]
    if exp and info_file in report["files"]:
        n = pd.read_stata(data_dir / info_file, columns=[hh_var], convert_categoricals=False)[hh_var].nunique()
        (report["info"] if n == exp else report["errors"]).append(f"households in {info_file}: {n:,} (expected {exp:,})")

    # consumption items by recall part
    mod = spec.get("modules", {}).get("consumption")
    if mod and mod["file"] in report["files"]:
        items = pd.read_stata(data_dir / mod["file"], columns=[mod["item_var"]],
                              convert_categoricals=False)[mod["item_var"]].dropna().astype("int64")
        codes = sorted(c for c in items.unique() if c >= mod.get("item_min", 0))
        parts = pd.Series([recall_rule(c, mod["recall"])["part"] for c in codes]).value_counts().sort_index()
        report["info"].append("consumption item codes by recall part: " + ", ".join(f"{p} {n}" for p, n in parts.items()))
    return report


def summary(report: dict) -> str:
    ok = not report["errors"] and not report["spec_problems"]
    lines = [f"Round {report['round']}: {'PASSED' if ok else 'FAILED'}  "
             f"({len(report['files'])} files checked, {len(report['errors'])} errors, {len(report['warnings'])} warnings)"]
    for key in ("spec_problems", "errors", "warnings", "info"):
        for msg in report[key]:
            lines.append(f"  [{key.rstrip('s').replace('spec_problem', 'spec')}] {msg}")
    return "\n".join(lines)


def write_manifest(report: dict, path: str | Path) -> Path:
    path = Path(path)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path
