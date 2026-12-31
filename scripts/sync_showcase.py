"""Mirror this repo's tracked files into the public showcase copy.

The showcase is a separate public repository. This script copies exactly what git tracks,
applies the exclusion rules, and preserves files the showcase owns (its rewritten README).

Usage:
    node scripts/sut-health-check.mjs          # unrelated, see package.json
    python scripts/sync_showcase.py --dest ../Opencart-Playwright-Typescript-Automation-showcase --dry-run
    python scripts/sync_showcase.py --dest ../Opencart-Playwright-Typescript-Automation-showcase

Exit codes: 0 = in sync or synced, 1 = drift found under --check, 2 = usage error.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

# Never copied, even when tracked. Secrets, dependencies, caches, build output, scratch.
EXCLUDED_DIRS: tuple[str, ...] = (
    ".git",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    "playwright-report",
    "test-results",
    "blob-report",
    "packages/pw-core/dist",
    "playwright/.cache",
    "playwright/.auth",
)
EXCLUDED_SUFFIXES: tuple[str, ...] = (".pyc", ".pyo", ".log")
EXCLUDED_NAMES: tuple[str, ...] = (".env", ".env.local", ".DS_Store")

# The showcase owns these: its README is rewritten from the implementation, not copied.
PRESERVED: tuple[str, ...] = ("README.md",)


def tracked_files(source: Path) -> list[str]:
    """Repo-relative POSIX paths of every file git tracks in ``source``."""
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("git not found on PATH")
    out = subprocess.run(
        [git, "ls-files", "-z"],
        cwd=source,
        check=True,
        capture_output=True,
    ).stdout
    return [p.decode("utf-8") for p in out.split(b"\0") if p]


def is_excluded(rel: str) -> bool:
    """True when a tracked path must not reach the public copy."""
    name = rel.rsplit("/", 1)[-1]
    if name in EXCLUDED_NAMES:
        return True
    if name.endswith(EXCLUDED_SUFFIXES):
        return True
    return any(rel == d or rel.startswith(d + "/") for d in EXCLUDED_DIRS)


def wanted(source: Path) -> list[str]:
    """Tracked, non-excluded, non-preserved, present-on-disk paths, sorted."""
    return sorted(
        rel
        for rel in tracked_files(source)
        if not is_excluded(rel)
        and rel not in PRESERVED
        and (source / rel).is_file()
    )


def plan(source: Path, dest: Path) -> tuple[list[str], list[str], list[str]]:
    """Return (to_copy, to_delete, unchanged) as repo-relative paths."""
    keep = wanted(source)
    keep_set = set(keep)
    to_copy: list[str] = []
    unchanged: list[str] = []
    for rel in keep:
        target = dest / rel
        if target.is_file() and target.read_bytes() == (source / rel).read_bytes():
            unchanged.append(rel)
        else:
            to_copy.append(rel)

    to_delete: list[str] = []
    if dest.is_dir():
        for path in dest.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(dest).as_posix()
            if rel in keep_set or rel in PRESERVED or rel.startswith(".git/"):
                continue
            to_delete.append(rel)
    return to_copy, sorted(to_delete), unchanged


def apply(source: Path, dest: Path, to_copy: list[str], to_delete: list[str]) -> None:
    """Copy changed files and remove files the source no longer tracks."""
    for rel in to_delete:
        (dest / rel).unlink()
    for rel in to_copy:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / rel, target)
    # Prune directories left empty by deletions.
    for path in sorted(dest.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if path.is_dir() and not path.name.startswith(".git") and not any(path.iterdir()):
            path.rmdir()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path.cwd(), help="repo root")
    parser.add_argument("--dest", type=Path, required=True, help="showcase root")
    parser.add_argument("--dry-run", action="store_true", help="report, change nothing")
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 when the showcase differs from the source",
    )
    args = parser.parse_args(argv)

    source = args.source.resolve()
    dest = args.dest.resolve()
    if not (source / ".git").exists():
        print(f"error: {source} is not a git repo", file=sys.stderr)
        return 2

    to_copy, to_delete, unchanged = plan(source, dest)
    drift = bool(to_copy or to_delete)

    print(f"source: {source}")
    print(f"dest:   {dest}")
    print(f"copy: {len(to_copy)}  delete: {len(to_delete)}  unchanged: {len(unchanged)}")
    for rel in to_copy:
        print(f"  + {rel}")
    for rel in to_delete:
        print(f"  - {rel}")

    if args.check:
        return 1 if drift else 0
    if args.dry_run or not drift:
        return 0

    dest.mkdir(parents=True, exist_ok=True)
    apply(source, dest, to_copy, to_delete)
    print("synced")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
