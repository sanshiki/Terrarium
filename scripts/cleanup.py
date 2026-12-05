"""Bound run history. Preview: python scripts/cleanup.py; delete: add --apply."""
import argparse
import math
import os
import re
import shutil
import stat
import time
from dataclasses import dataclass
from pathlib import Path

from common import terrarium_dir


@dataclass(frozen=True)
class Policy:
    keep_runs: int = 20
    max_bytes: int = 2 * 1024 ** 3
    max_days: float = 7


@dataclass(frozen=True)
class Entry:
    path: Path
    size: int
    modified: float
    protected: bool


def is_link(path: Path) -> bool:
    """Include Windows junctions and other reparse points, also on Python 3.10."""
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def tree_info(path: Path) -> tuple[int, float, bool]:
    """Never traverse links; protect trees containing them from recursive deletion."""
    size, modified, linked = 0, path.stat().st_mtime, False
    for child in path.iterdir():
        if is_link(child):
            linked = True
        elif child.is_dir():
            child_size, child_modified, child_linked = tree_info(child)
            size += child_size
            modified = max(modified, child_modified)
            linked |= child_linked
        else:
            info = child.stat()
            size += info.st_size
            modified = max(modified, info.st_mtime)
    return size, modified, linked


def plan_cleanup(root: Path, policy: Policy, protect=(), now=None) -> tuple[list[Entry], list[Entry]]:
    """Only timestamp directories directly inside runs are managed. Newest always survives."""
    now = time.time() if now is None else now
    root = root.resolve()
    if not root.exists():
        return [], []
    protected = {Path(p).resolve() for p in protect}
    protected.add((root / "latest").resolve())
    entries = []
    for path in sorted(root.iterdir(), reverse=True):
        if not re.fullmatch(r"\d{8}-\d{6}", path.name) or is_link(path) or not path.is_dir():
            continue
        size, modified, linked = tree_info(path)
        # A recently interrupted/in-progress run may not have written its summary yet.
        active = not (path / "summary.md").is_file() and now - modified < 86400
        pinned = (path / ".keep").exists()
        entries.append(Entry(path, size, modified,
                             not entries or path in protected or active or pinned or linked))
    remaining_count = len(entries)
    remaining_bytes = sum(e.size for e in entries)
    delete = []
    for entry in reversed(entries):
        expired = policy.max_days > 0 and now - entry.modified > policy.max_days * 86400
        over_count = policy.keep_runs > 0 and remaining_count > policy.keep_runs
        over_size = policy.max_bytes > 0 and remaining_bytes > policy.max_bytes
        if not entry.protected and (expired or over_count or over_size):
            delete.append(entry)
            remaining_count -= 1
            remaining_bytes -= entry.size
    return entries, delete


def cleanup_runs(root: Path, policy: Policy, protect=(), apply=False, report=print) -> tuple[int, int]:
    """Recheck boundaries and protection before each deletion; errors never fail a test run."""
    try:
        entries, delete = plan_cleanup(root, policy, protect)
    except OSError as exc:
        report(f"cleanup skipped: {exc}")
        return 0, 0
    count, freed = 0, 0
    resolved_root = root.resolve()
    protected = {Path(p).resolve() for p in protect}
    protected.add((resolved_root / "latest").resolve())
    for entry in delete:
        if not apply:
            report(f"would remove {entry.path.name}: {entry.size / 1024 ** 2:.1f} MiB")
            count += 1
            freed += entry.size
            continue
        try:
            path = entry.path
            if (is_link(path) or path.resolve().parent != resolved_root
                    or path.resolve() in protected or (path / ".keep").exists()):
                continue
            _, modified, linked = tree_info(path)
            if linked or (not (path / "summary.md").is_file() and time.time() - modified < 86400):
                continue
            shutil.rmtree(path)
            count += 1
            freed += entry.size
        except OSError as exc:
            report(f"cleanup could not remove {entry.path.name}: {exc}")
    remaining = sum(e.size for e in entries) - freed
    if count or not apply:
        report(f"cleanup {'removed' if apply else 'preview'}: {count} runs, "
               f"{freed / 1024 ** 3:.2f} GiB; remaining {remaining / 1024 ** 3:.2f} GiB")
    if ((policy.max_bytes and remaining > policy.max_bytes)
            or (policy.keep_runs and len(entries) - count > policy.keep_runs)):
        report("cleanup: protected runs prevent reaching the limit (newest/latest, current, "
               ".keep, unfinished within 24h, or linked trees)")
    return count, freed


def nonnegative_int(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return number


def nonnegative_float(value):
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("must be finite and nonnegative")
    return number


def add_retention_options(parser):
    parser.add_argument("--keep-runs", type=nonnegative_int, default=20,
                        help="maximum retained runs (default 20; 0 disables count limit)")
    parser.add_argument("--max-run-gib", type=nonnegative_float, default=2,
                        help="run history size in GiB (default 2; 0 disables size limit)")
    parser.add_argument("--max-run-days", type=nonnegative_float, default=7,
                        help="maximum run age in days (default 7; 0 disables age limit)")


def policy_from_args(args):
    return Policy(args.keep_runs, int(args.max_run_gib * 1024 ** 3), args.max_run_days)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_retention_options(parser)
    parser.add_argument("--apply", action="store_true", help="delete the previewed old runs")
    args = parser.parse_args()
    cleanup_runs(terrarium_dir() / "runs", policy_from_args(args), apply=args.apply)


if __name__ == "__main__":
    main()
