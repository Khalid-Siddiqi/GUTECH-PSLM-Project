"""File discovery, Git-LFS pointer detection, hashing, reading. Never writes next to the originals."""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

import pandas as pd

from .errors import LFSPointerError

LFS_PREFIX = b"version https://git-lfs.github.com"


def detect_lfs_pointer(path: Path | str) -> dict | None:
    """Return pointer details if `path` is a Git LFS pointer file, else None."""
    path = Path(path)
    with open(path, "rb") as fh:
        head = fh.read(1024)
    if not head.startswith(LFS_PREFIX):
        return None
    text = head.decode("utf-8", errors="replace")
    oid = re.search(r"oid sha256:([0-9a-f]+)", text)
    size = re.search(r"^size (\d+)", text, flags=re.M)
    return {
        "pointer_bytes": path.stat().st_size,
        "oid": oid.group(1) if oid else None,
        "real_size_bytes": int(size.group(1)) if size else None,
    }


def read_dta(path: Path | str) -> pd.DataFrame:
    """pd.read_stata(path, convert_categoricals=False), after refusing Git LFS pointers."""
    path = Path(path)
    ptr = detect_lfs_pointer(path)
    if ptr:
        real = f" (real size {ptr['real_size_bytes'] / 1e6:.1f} MB)" if ptr["real_size_bytes"] else ""
        raise LFSPointerError(
            f"{path.name} is a Git LFS pointer ({ptr['pointer_bytes']} bytes), not a Stata file{real}. "
            "Install Git LFS and run `git lfs pull`, or re-download the real file / use the zipped copy, then re-run."
        )
    return pd.read_stata(path, convert_categoricals=False)


def sha256_file(path: Path | str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while block := fh.read(chunk):
            h.update(block)
    return h.hexdigest()


def discover_dta_files(root: Path, exclude_dirs: list[Path] | None = None) -> list[Path]:
    """All *.dta under `root` (any case, any depth), skipping hidden dirs and `exclude_dirs`."""
    root = Path(root).resolve()
    excl = [Path(e).resolve() for e in (exclude_dirs or [])]
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath).resolve()
        dirnames[:] = [
            d for d in dirnames
            if not d.startswith(".") and d != "__pycache__" and (here / d).resolve() not in excl
        ]
        for fn in filenames:
            if fn.lower().endswith(".dta"):
                found.append(here / fn)
    return sorted(found, key=lambda p: (str(p.parent).lower(), p.name.lower()))


def assign_output_names(paths: list[Path], root: Path) -> dict[Path, str]:
    """Output basename per input. Stem is kept; duplicates (same stem in different folders) get a folder suffix."""
    by_stem: dict[str, list[Path]] = {}
    for p in paths:
        by_stem.setdefault(p.stem.lower(), []).append(p)
    out: dict[Path, str] = {}
    for stem, group in by_stem.items():
        for p in group:
            if len(group) == 1:
                out[p] = p.stem
            else:
                rel = p.parent.relative_to(root) if root in p.parents or p.parent == root else p.parent
                suffix = re.sub(r"[^A-Za-z0-9]+", "_", str(rel)).strip("_") or "root"
                out[p] = f"{p.stem}__{suffix}"
    return out


def find_local_docs(data_dir: Path) -> dict:
    """Look for a README and stata_to_csv.py in data_dir, its parent and grandparent."""
    data_dir = Path(data_dir).resolve()
    readme = None
    converter = None
    for d in [data_dir, data_dir.parent, data_dir.parent.parent]:
        if not d.exists():
            continue
        for fn in sorted(os.listdir(d)):
            low = fn.lower()
            if readme is None and low.startswith("readme") and low.endswith((".md", ".txt", ".rst")):
                readme = d / fn
            if converter is None and low == "stata_to_csv.py":
                converter = d / fn
    return {"readme": readme, "stata_to_csv": converter}
