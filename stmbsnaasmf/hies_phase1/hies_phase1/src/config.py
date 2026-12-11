"""Typed loading of the YAML config files in config/. All lookups are keyed by lower-cased file stem."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .errors import ConfigError

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"


def file_key(path_or_name: Path | str) -> str:
    """Config key for a data file: lower-cased stem ('Sec_03a_diarrhoea.dta' -> 'sec_03a_diarrhoea')."""
    return Path(path_or_name).stem.lower()


@dataclass(frozen=True)
class SentinelRule:
    file: str
    columns: tuple[str, ...]
    codes: tuple[float, ...]
    label: str = ""


@dataclass(frozen=True)
class StructuralCodeRule:
    file: str
    columns: tuple[str, ...]
    codes: dict  # code -> meaning (documented, never replaced)


@dataclass(frozen=True)
class NonAmountCode:
    """An item code whose value cell is NOT a rupee amount (yes/no flag, district code, ...)."""
    code: int
    kind: str
    allowed: tuple[float, ...] = ()  # expected values of the value cell, when the questionnaire fixes them


@dataclass(frozen=True)
class ItemFileConfig:
    file: str
    item_column: tuple[str, ...] = ("itc", "code")
    total_codes: tuple[int, ...] = ()
    header_codes: tuple[int, ...] = ()       # header lines listed in the questionnaire (no data cells)
    header_multiples: tuple[int, ...] = ()   # README rule, e.g. 1000 -> "group headers ending in 000"
    flag_multiples: tuple[int, ...] = ()
    value_column: str | None = None          # column holding the answer in code-per-row files (README: c02)
    non_amount_codes: tuple[NonAmountCode, ...] = ()


@dataclass(frozen=True)
class ProductCheck:
    """QC only: a * b should equal c (e.g. monthly amount x months = total)."""
    file: str
    a: str
    b: str
    c: str
    tolerance: float = 1.0
    warn_share: float = 0.05
    source: str = ""


@dataclass(frozen=True)
class LabelOverride:
    file: str
    columns: tuple[str, ...]
    labels: dict
    source: str = ""


@dataclass(frozen=True)
class FileSpec:
    file: str
    grain: str
    key: tuple[str, ...]
    key_source: str = "readme"
    rows: int | None = None
    households: int | None = None
    item_column: tuple[str, ...] | None = None


@dataclass(frozen=True)
class DkDecision:
    """A human decision about a don't-know-looking value label that is NOT turned into missing."""
    file: str
    column: str
    codes: tuple[int, ...]
    decision: str   # keep_raw_category | substantive_reason | not_a_dk
    note: str = ""


@dataclass(frozen=True)
class ReviewedException:
    """A known, accepted FAIL/WARN. Matches only while `detail_contains` still appears in the check detail,
    so if the numbers change the original FAIL/WARN comes back."""
    file: str
    check: str
    detail_contains: str
    note: str


@dataclass
class Settings:
    id_columns: tuple[str, ...] = ("prcode", "hhno", "hhcode", "idc")
    secondary_integer_columns: tuple[str, ...] = ("ino", "itc", "code", "ind_code", "sheetno")
    quarter_canonical: str = "quarter"
    add_islamabad_flag: bool = True
    sentinel_audit_columns: bool = True
    csv_row_limit: int = 1_048_575
    weight_file_stems: tuple[str, ...] = ("weight",)
    weight_column: str = "weight"
    extended_missing_probe_rows: int | None = 250_000
    weighted_households_total_approx: float | None = 40_100_000
    weighted_households_tolerance: float = 0.01
    full_coverage_households: int | None = 30_123


@dataclass
class Config:
    settings: Settings = field(default_factory=Settings)
    sentinels: list[SentinelRule] = field(default_factory=list)
    structural_codes: list[StructuralCodeRule] = field(default_factory=list)
    item_files: dict[str, ItemFileConfig] = field(default_factory=dict)
    label_overrides: list[LabelOverride] = field(default_factory=list)
    file_specs: dict[str, FileSpec] = field(default_factory=dict)
    product_checks: list[ProductCheck] = field(default_factory=list)
    dk_decisions: list[DkDecision] = field(default_factory=list)
    reviewed_exceptions: list[ReviewedException] = field(default_factory=list)

    def sentinels_for(self, key: str) -> list[SentinelRule]:
        return [r for r in self.sentinels if r.file == key]

    def structural_for(self, key: str) -> list[StructuralCodeRule]:
        return [r for r in self.structural_codes if r.file == key]

    def product_checks_for(self, key: str) -> list[ProductCheck]:
        return [c for c in self.product_checks if c.file == key]

    def overrides_for(self, key: str) -> list[LabelOverride]:
        return [o for o in self.label_overrides if o.file == key]


def validate_sentinel_rules(rules: list[SentinelRule]) -> None:
    """A (file, column) pair may appear in at most one rule, so replacement counts stay unambiguous."""
    seen: dict[tuple[str, str], int] = {}
    for i, rule in enumerate(rules):
        if not rule.codes:
            raise ConfigError(f"sentinel rule #{i} for {rule.file!r} has no codes")
        for col in rule.columns:
            k = (rule.file, col)
            if k in seen:
                raise ConfigError(f"duplicate sentinel rule for (file={rule.file!r}, column={col!r})")
            seen[k] = i


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a YAML mapping at top level")
    return data


def _tuple(x: Any) -> tuple:
    if x is None:
        return ()
    if isinstance(x, (list, tuple)):
        return tuple(x)
    return (x,)


def load_config(config_dir: Path | str | None = None) -> Config:
    cdir = Path(config_dir) if config_dir else DEFAULT_CONFIG_DIR
    cfg = Config()

    s = _read_yaml(cdir / "settings.yaml")
    st = cfg.settings
    for name in Settings.__dataclass_fields__:
        if name in s:
            val = s[name]
            setattr(st, name, tuple(val) if isinstance(val, list) else val)

    sent = _read_yaml(cdir / "sentinels.yaml")
    for r in sent.get("sentinels", []) or []:
        cfg.sentinels.append(
            SentinelRule(
                file=str(r["file"]).lower(),
                columns=_tuple(r["columns"]),
                codes=_tuple(r["codes"]),
                label=str(r.get("label", "")),
            )
        )
    validate_sentinel_rules(cfg.sentinels)
    for r in sent.get("structural_codes", []) or []:
        cfg.structural_codes.append(
            StructuralCodeRule(file=str(r["file"]).lower(), columns=_tuple(r["columns"]), codes=dict(r["codes"]))
        )

    items = _read_yaml(cdir / "item_totals.yaml")
    for fkey, r in (items.get("item_files") or {}).items():
        cfg.item_files[str(fkey).lower()] = ItemFileConfig(
            file=str(fkey).lower(),
            item_column=_tuple(r.get("item_column", ("itc", "code"))),
            total_codes=tuple(int(c) for c in _tuple(r.get("total_codes"))),
            header_codes=tuple(int(c) for c in _tuple(r.get("header_codes"))),
            value_column=r.get("value_column"),
            non_amount_codes=tuple(
                NonAmountCode(code=int(k), kind=str(v["kind"]), allowed=tuple(_tuple(v.get("allowed"))))
                for k, v in (r.get("non_amount_codes") or {}).items()),
            header_multiples=tuple(int(c) for c in _tuple(r.get("header_multiples"))),
            flag_multiples=tuple(int(c) for c in _tuple(r.get("flag_multiples"))),
        )

    lab = _read_yaml(cdir / "label_overrides.yaml")
    for r in lab.get("overrides", []) or []:
        cfg.label_overrides.append(
            LabelOverride(
                file=str(r["file"]).lower(),
                columns=_tuple(r["columns"]),
                labels={int(k): str(v) for k, v in dict(r["labels"]).items()},
                source=str(r.get("source", "")),
            )
        )

    specs = _read_yaml(cdir / "file_specs.yaml")
    for fkey, r in (specs.get("files") or {}).items():
        cfg.file_specs[str(fkey).lower()] = FileSpec(
            file=str(fkey).lower(),
            grain=str(r["grain"]),
            key=_tuple(r["key"]),
            key_source=str(r.get("key_source", "readme")),
            rows=r.get("rows"),
            households=r.get("households"),
            item_column=_tuple(r["item_column"]) if r.get("item_column") else None,
        )
    checks = _read_yaml(cdir / "consistency_checks.yaml")
    for r in checks.get("product_checks", []) or []:
        cfg.product_checks.append(ProductCheck(
            file=str(r["file"]).lower(), a=r["a"], b=r["b"], c=r["c"], tolerance=float(r.get("tolerance", 1.0)),
            warn_share=float(r.get("warn_share", 0.05)), source=str(r.get("source", ""))))
    for r in (_read_yaml(cdir / "dk_decisions.yaml").get("decisions") or []):
        cfg.dk_decisions.append(DkDecision(file=str(r["file"]).lower(), column=r["column"],
                                           codes=tuple(int(c) for c in _tuple(r["codes"])), decision=str(r["decision"]),
                                           note=str(r.get("note", ""))))
    for r in (_read_yaml(cdir / "reviewed_exceptions.yaml").get("exceptions") or []):
        cfg.reviewed_exceptions.append(ReviewedException(file=str(r["file"]).lower(), check=r["check"],
                                                         detail_contains=str(r["detail_contains"]), note=str(r["note"])))
    return cfg
