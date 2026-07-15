#!/usr/bin/env python3
"""Synchronize the canonical Paper2PPT Skill into its plugin package."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil


PLUGIN_SKILL = Path("plugins/paper2ppt/skills/paper2ppt")
RUNTIME_HELPERS = ("preflight.py", "inspect_pptx.py")


def _desired_files(root: Path) -> dict[Path, Path]:
    target = root / PLUGIN_SKILL
    desired = {target / "SKILL.md": root / "SKILL.md"}

    references = root / "references"
    if references.is_dir():
        for source in sorted(path for path in references.rglob("*") if path.is_file()):
            desired[target / "references" / source.relative_to(references)] = source

    for name in RUNTIME_HELPERS:
        source = root / "scripts" / name
        if source.is_file():
            desired[target / "scripts" / name] = source

    return desired


def _stale_files(root: Path, desired: dict[Path, Path]) -> list[Path]:
    target = root / PLUGIN_SKILL
    desired_paths = set(desired)
    stale: list[Path] = []
    for directory in (target / "references", target / "scripts"):
        if directory.is_dir():
            stale.extend(
                path
                for path in directory.rglob("*")
                if (path.is_file() or path.is_symlink()) and path not in desired_paths
            )
    return sorted(stale)


def sync(root: Path, *, check: bool = False) -> list[str]:
    """Return drift actions and, unless checking, synchronize managed files."""
    root = root.resolve()
    desired = _desired_files(root)
    changes: list[str] = []

    for destination, source in desired.items():
        if not destination.is_file() or destination.read_bytes() != source.read_bytes():
            changes.append(f"update:{destination.relative_to(root)}")
            if not check:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)

    for stale in _stale_files(root, desired):
        changes.append(f"remove:{stale.relative_to(root)}")
        if not check:
            stale.unlink()

    if not check:
        target = root / PLUGIN_SKILL
        for managed in (target / "references", target / "scripts"):
            if managed.is_dir():
                for directory in sorted(
                    (path for path in managed.rglob("*") if path.is_dir()),
                    key=lambda path: len(path.parts),
                    reverse=True,
                ):
                    if not any(directory.iterdir()):
                        directory.rmdir()
                if not any(managed.iterdir()):
                    managed.rmdir()

    return changes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Synchronize the canonical Paper2PPT Skill into the plugin package."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Report drift without modifying files.",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    changes = sync(root, check=args.check)

    if args.check and changes:
        for change in changes:
            print(change)
        return 1
    if changes:
        for change in changes:
            print(change)
    else:
        print("Paper2PPT plugin mirror is synchronized.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
