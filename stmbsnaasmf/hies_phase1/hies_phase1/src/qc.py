"""QC data structures + report writers (Markdown, JSON, CSV). Reports cover EVERY .dta file found,
including ones that failed (e.g. Git LFS pointers)."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd

STATUS_ORDER = {"FAIL": 0, "WARN": 1, "REVIEWED": 2, "PASS": 3, "INFO": 4, "SKIP": 5}


@dataclass
class Check:
    name: str
    status: str  # FAIL | WARN | REVIEWED | PASS | INFO | SKIP
    detail: str = ""


@dataclass
class FileQC:
    file: str
    key: str
    rel_path: str
    status: str = "OK"  # OK | FAILED
    error: str = ""
    grain: str = ""
    rows_raw: int | None = None
    rows_clean: int | None = None
    n_columns_raw: int | None = None
    n_households: int | None = None
    checks: list[Check] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)

    def add(self, name: str, status: str, detail: str = "") -> None:
        self.checks.append(Check(name, status, detail))

    def count(self, status: str) -> int:
        return sum(1 for c in self.checks if c.status == status)


def apply_reviewed_exceptions(qc: FileQC, exceptions: list) -> None:
    """Downgrade FAIL/WARN checks that match a recorded exception to REVIEWED (original text kept in the detail)."""
    for c in qc.checks:
        if c.status not in ("FAIL", "WARN"):
            continue
        for ex in exceptions:
            if ex.file == qc.key and ex.check == c.name and ex.detail_contains in c.detail:
                c.detail = f"{c.detail}  [was {c.status}; REVIEWED: {ex.note}]"
                c.status = "REVIEWED"
                break


def _fmt(n) -> str:
    return "" if n is None else f"{n:,}"


def build_summary_frame(files: list[FileQC]) -> pd.DataFrame:
    return pd.DataFrame([{
        "file": f.file, "status": f.status, "grain": f.grain, "rows_raw": f.rows_raw, "rows_clean": f.rows_clean,
        "households": f.n_households, "n_fail": f.count("FAIL"), "n_warn": f.count("WARN"), "n_reviewed": f.count("REVIEWED"), "error": f.error,
    } for f in files])


def render_markdown(files: list[FileQC], global_checks: list[Check], run_info: dict) -> str:
    L: list[str] = []
    L.append("# HIES 2024-25 Phase 1 QC report\n")
    L.append(f"- Run: {run_info.get('timestamp', '')}  |  data dir: `{run_info.get('data_dir', '')}`")
    L.append(f"- Files found: **{len(files)}**, failed: **{sum(f.status == 'FAILED' for f in files)}**, "
             f"checks FAIL: **{sum(f.count('FAIL') for f in files) + sum(c.status == 'FAIL' for c in global_checks)}**, "
             f"WARN: **{sum(f.count('WARN') for f in files) + sum(c.status == 'WARN' for c in global_checks)}**, "
             f"REVIEWED (known, accepted): **{sum(f.count('REVIEWED') for f in files)}**")
    L.append("- Status legend: FAIL needs fixing, WARN needs a human look, REVIEWED was FAIL/WARN but is recorded in config/reviewed_exceptions.yaml, PASS ok, INFO context, SKIP not run (reason given)\n")

    L.append("## Run-level checks\n")
    for c in sorted(global_checks, key=lambda c: STATUS_ORDER.get(c.status, 9)):
        L.append(f"- **{c.status}** `{c.name}`: {c.detail}")
    L.append("\n## Overview\n")
    L.append("| file | status | grain | rows raw | rows clean | households | FAIL | WARN |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|")
    for f in files:
        L.append(f"| {f.file} | {f.status} | {f.grain} | {_fmt(f.rows_raw)} | {_fmt(f.rows_clean)} | {_fmt(f.n_households)} | {f.count('FAIL')} | {f.count('WARN')} |")
    L.append("\n## Per-file detail\n")
    for f in files:
        L.append(f"### {f.file}  ({f.status})")
        L.append(f"`{f.rel_path}`" + (f", grain: {f.grain}" if f.grain else ""))
        if f.error:
            L.append(f"\n> **ERROR:** {f.error}")
        L.append("")
        for c in sorted(f.checks, key=lambda c: STATUS_ORDER.get(c.status, 9)):
            L.append(f"- **{c.status}** `{c.name}`: {c.detail}")
        if f.outputs:
            L.append("- outputs: " + ", ".join(f"`{o}`" for o in f.outputs))
        L.append("")
    return "\n".join(L)


def write_reports(qc_dir: Path, files: list[FileQC], global_checks: list[Check], run_info: dict,
                  sentinel_log: list[dict], structural_log: list[dict], flagged_items: list[dict]) -> None:
    qc_dir.mkdir(parents=True, exist_ok=True)
    (qc_dir / "qc_report.md").write_text(render_markdown(files, global_checks, run_info), encoding="utf-8")
    payload = {"run": run_info, "global_checks": [asdict(c) for c in global_checks], "files": [asdict(f) for f in files]}
    (qc_dir / "qc_report.json").write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    build_summary_frame(files).to_csv(qc_dir / "qc_summary.csv", index=False)
    rows = [{"file": f.file, "check": c.name, "status": c.status, "detail": c.detail} for f in files for c in f.checks]
    pd.DataFrame(rows, columns=["file", "check", "status", "detail"]).to_csv(qc_dir / "qc_checks.csv", index=False)
    pd.DataFrame(sentinel_log, columns=["file", "column", "code", "n_replaced", "status", "label"]).to_csv(
        qc_dir / "sentinel_replacements.csv", index=False)
    pd.DataFrame(structural_log, columns=["file", "column", "code", "meaning", "n_rows", "status"]).to_csv(
        qc_dir / "structural_codes_counts.csv", index=False)
    pd.DataFrame(flagged_items, columns=["file", "code", "n_rows", "n_households", "status"]).to_csv(
        qc_dir / "flagged_item_codes.csv", index=False)
