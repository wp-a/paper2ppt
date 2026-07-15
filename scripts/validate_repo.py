#!/usr/bin/env python3
"""Validate Paper2PPT repository identity, packaging, and trigger fixtures."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any, Iterable

import yaml


PLUGIN_SKILL = Path("plugins/paper2ppt/skills/paper2ppt")
RUNTIME_HELPERS = ("preflight.py", "inspect_pptx.py")
TRIGGER_KEYS = {"id", "query", "should_trigger", "category"}
MIN_TRIGGER_CASES_PER_SIDE = 10
MIN_TRIGGER_CATEGORIES_PER_SIDE = 10
LEGACY_PATTERNS = (
    re.compile(r"nature-paper2ppt", re.IGNORECASE),
    re.compile(r"\bnature[ -]style\b", re.IGNORECASE),
)
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def finding(code: str, path: Path | str, message: str) -> dict[str, str]:
    """Create a stable validation finding for human and JSON reports."""
    return {"code": code, "path": Path(path).as_posix(), "message": message}


def _read_text(path: Path) -> tuple[str | None, list[dict[str, str]]]:
    try:
        return path.read_text(encoding="utf-8"), []
    except (OSError, UnicodeError) as error:
        return None, [finding("file.unreadable", path, str(error))]


def _read_json(path: Path) -> tuple[Any | None, list[dict[str, str]]]:
    text, errors = _read_text(path)
    if text is None:
        return None, errors
    try:
        return json.loads(text), []
    except json.JSONDecodeError as error:
        return None, [finding("json.malformed", path, str(error))]


def _parse_skill(path: Path) -> tuple[dict[str, Any] | None, str, list[dict[str, str]]]:
    text, errors = _read_text(path)
    if text is None:
        return None, "", errors
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        return None, text, [
            finding("skill.frontmatter", path, "missing or malformed YAML frontmatter")
        ]
    try:
        metadata = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        return None, text[match.end() :], [
            finding("skill.frontmatter", path, f"invalid YAML frontmatter: {error}")
        ]
    if not isinstance(metadata, dict):
        return None, text[match.end() :], [
            finding("skill.frontmatter", path, "frontmatter must be a mapping")
        ]
    return metadata, text[match.end() :], []


def validate_skill_frontmatter(root: Path) -> list[dict[str, str]]:
    """Validate the shared Codex/Claude metadata subset on both Skill copies."""
    errors: list[dict[str, str]] = []
    for relative in (Path("SKILL.md"), PLUGIN_SKILL / "SKILL.md"):
        path = root / relative
        metadata, _, parse_errors = _parse_skill(path)
        errors.extend(parse_errors)
        if metadata is None:
            continue
        if set(metadata) != {"name", "description"}:
            errors.append(
                finding(
                    "skill.frontmatter-fields",
                    relative,
                    "frontmatter must contain only name and description",
                )
            )
        if metadata.get("name") != "paper2ppt":
            errors.append(
                finding("skill.name", relative, "Skill name must be paper2ppt")
            )
        description = metadata.get("description")
        if not isinstance(description, str):
            errors.append(
                finding("skill.description", relative, "description must be a string")
            )
            continue
        normalized = " ".join(description.split())
        trigger_only = normalized.lower().startswith("use when ")
        negative_boundary = bool(re.search(r"\bnot for\b", normalized, re.IGNORECASE))
        process_summary = bool(
            re.search(r"\b(?:first|then|workflow|steps?)\b", normalized, re.IGNORECASE)
            or re.search(
                r"\b(?:it|this skill|the skill|paper2ppt)\s+"
                r"(?:extracts?|analy[sz]es?|builds?|creates?|generates?|"
                r"validates?|renders?|checks?|selects?|writes?)\b",
                normalized,
                re.IGNORECASE,
            )
        )
        if not (
            1 <= len(normalized) <= 1024
            and trigger_only
            and negative_boundary
            and not process_summary
        ):
            errors.append(
                finding(
                    "skill.description",
                    relative,
                    "description must be 1-1024 characters, start with 'Use when', "
                    "include a 'Not for' boundary, and contain no workflow summary",
                )
            )
    return errors


def _active_markdown_files(root: Path) -> list[Path]:
    files = [root / "SKILL.md", *sorted(root.glob("README*.md"))]
    files.extend(sorted((root / "references").rglob("*.md")))
    packaged = root / PLUGIN_SKILL
    files.append(packaged / "SKILL.md")
    files.extend(sorted((packaged / "references").rglob("*.md")))
    return [path for path in files if path.is_file()]


def _local_markdown_target(raw_target: str) -> str | None:
    target = raw_target.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1].strip()
    if not target or target.startswith(("#", "http://", "https://", "mailto:", "data:")):
        return None
    target = target.split(maxsplit=1)[0]
    return target.split("#", 1)[0].split("?", 1)[0] or None


def validate_markdown_references(root: Path) -> list[dict[str, str]]:
    """Check relative links in active Markdown without traversing historical docs."""
    errors: list[dict[str, str]] = []
    resolved_root = root.resolve()
    for source in _active_markdown_files(root):
        text, read_errors = _read_text(source)
        errors.extend(read_errors)
        if text is None:
            continue
        for raw_target in MARKDOWN_LINK.findall(text):
            local_target = _local_markdown_target(raw_target)
            if local_target is None:
                continue
            destination = (source.parent / local_target).resolve(strict=False)
            if not destination.is_relative_to(resolved_root) or not destination.is_file():
                errors.append(
                    finding(
                        "markdown.missing-reference",
                        source.relative_to(root),
                        f"relative Markdown target does not exist: {local_target}",
                    )
                )
    return errors


def _file_set(directory: Path) -> set[Path]:
    if not directory.is_dir():
        return set()
    return {path.relative_to(directory) for path in directory.rglob("*") if path.is_file()}


def _compare_mirror_file(
    root: Path, canonical: Path, packaged: Path
) -> list[dict[str, str]]:
    canonical_path = root / canonical
    packaged_path = root / packaged
    try:
        matches = (
            canonical_path.is_file()
            and packaged_path.is_file()
            and canonical_path.read_bytes() == packaged_path.read_bytes()
        )
    except OSError:
        matches = False
    if matches:
        return []
    return [
        finding(
            "mirror.drift",
            packaged,
            f"packaged file must exactly mirror {canonical.as_posix()}",
        )
    ]


def validate_plugin_mirror(root: Path) -> list[dict[str, str]]:
    """Check canonical Skill, reference, and runtime-helper package mirrors."""
    errors = _compare_mirror_file(root, Path("SKILL.md"), PLUGIN_SKILL / "SKILL.md")

    canonical_references = root / "references"
    packaged_references = root / PLUGIN_SKILL / "references"
    canonical_files = _file_set(canonical_references)
    packaged_files = _file_set(packaged_references)
    if canonical_files != packaged_files:
        errors.append(
            finding(
                "mirror.drift",
                PLUGIN_SKILL / "references",
                "packaged reference file set differs from canonical references",
            )
        )
    for relative in sorted(canonical_files & packaged_files):
        errors.extend(
            _compare_mirror_file(
                root,
                Path("references") / relative,
                PLUGIN_SKILL / "references" / relative,
            )
        )

    expected_scripts = {Path(name) for name in RUNTIME_HELPERS}
    packaged_scripts = _file_set(root / PLUGIN_SKILL / "scripts")
    if packaged_scripts != expected_scripts:
        errors.append(
            finding(
                "mirror.drift",
                PLUGIN_SKILL / "scripts",
                "packaged runtime script set must contain exactly the runtime helpers",
            )
        )
    for name in RUNTIME_HELPERS:
        errors.extend(
            _compare_mirror_file(
                root,
                Path("scripts") / name,
                PLUGIN_SKILL / "scripts" / name,
            )
        )
    return errors


def _plugin_entry(data: Any) -> dict[str, Any] | None:
    if not isinstance(data, dict) or not isinstance(data.get("plugins"), list):
        return None
    matches = [
        entry
        for entry in data["plugins"]
        if isinstance(entry, dict) and entry.get("name") == "paper2ppt"
    ]
    return matches[0] if len(matches) == 1 else None


def validate_release_metadata(root: Path) -> list[dict[str, str]]:
    """Keep VERSION, plugin manifests, and both marketplace entries aligned."""
    errors: list[dict[str, str]] = []
    version_text, version_errors = _read_text(root / "VERSION")
    errors.extend(version_errors)
    version = version_text.strip() if version_text is not None else ""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        errors.append(
            finding("release.version", "VERSION", "VERSION must be a semantic x.y.z release")
        )

    manifest_paths = (
        Path("plugins/paper2ppt/.codex-plugin/plugin.json"),
        Path("plugins/paper2ppt/.claude-plugin/plugin.json"),
    )
    for relative in manifest_paths:
        data, json_errors = _read_json(root / relative)
        errors.extend(json_errors)
        if not isinstance(data, dict):
            continue
        if data.get("name") != "paper2ppt":
            errors.append(finding("release.identity", relative, "manifest name must be paper2ppt"))
        if data.get("version") != version:
            errors.append(
                finding("release.version-drift", relative, "manifest version must match VERSION")
            )
        if data.get("license") != "MIT":
            errors.append(finding("release.license", relative, "manifest license must be MIT"))

    codex_path = Path(".agents/plugins/marketplace.json")
    codex_data, json_errors = _read_json(root / codex_path)
    errors.extend(json_errors)
    codex_entry = _plugin_entry(codex_data)
    if codex_entry is None:
        errors.append(
            finding("marketplace.entry", codex_path, "expected one paper2ppt plugin entry")
        )
    elif codex_entry.get("source") != {
        "source": "local",
        "path": "./plugins/paper2ppt",
    }:
        errors.append(
            finding("marketplace.source", codex_path, "Codex source must point to ./plugins/paper2ppt")
        )

    claude_path = Path(".claude-plugin/marketplace.json")
    claude_data, json_errors = _read_json(root / claude_path)
    errors.extend(json_errors)
    claude_entry = _plugin_entry(claude_data)
    if claude_entry is None:
        errors.append(
            finding("marketplace.entry", claude_path, "expected one paper2ppt plugin entry")
        )
    else:
        if claude_entry.get("source") != "./plugins/paper2ppt":
            errors.append(
                finding("marketplace.source", claude_path, "Claude source must point to ./plugins/paper2ppt")
            )
        if claude_entry.get("version") != version:
            errors.append(
                finding("release.version-drift", claude_path, "marketplace version must match VERSION")
            )
    return errors


def _identity_surfaces(root: Path) -> list[Path]:
    files: list[Path] = [root / "SKILL.md", *sorted(root.glob("README*.md"))]
    files.extend(sorted((root / "references").rglob("*.md")))
    files.extend(
        (
            root / ".agents/plugins/marketplace.json",
            root / ".claude-plugin/marketplace.json",
            root / "plugins/paper2ppt/.codex-plugin/plugin.json",
            root / "plugins/paper2ppt/.claude-plugin/plugin.json",
            root / PLUGIN_SKILL / "SKILL.md",
            root / PLUGIN_SKILL / "agents/openai.yaml",
        )
    )
    files.extend(sorted((root / PLUGIN_SKILL / "references").rglob("*.md")))
    return [path for path in files if path.is_file()]


def validate_active_identity(root: Path) -> list[dict[str, str]]:
    """Reject the retired product name and branded default style on active surfaces."""
    errors: list[dict[str, str]] = []
    for path in _identity_surfaces(root):
        text, read_errors = _read_text(path)
        errors.extend(read_errors)
        if text is None:
            continue
        for pattern in LEGACY_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(
                    finding(
                        "identity.legacy",
                        path.relative_to(root),
                        f"forbidden legacy branding: {match.group(0)}",
                    )
                )
                break
    return errors


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _duplicate_values(cases: Iterable[dict[str, Any]], key: str) -> set[str]:
    values = [case.get(key) for case in cases]
    strings = [value.strip() for value in values if _nonempty_string(value)]
    return {value for value in strings if strings.count(value) > 1}


def validate_trigger_cases(root: Path) -> list[dict[str, str]]:
    """Validate the deterministic discovery-boundary fixture contract."""
    relative = Path("tests/trigger_cases.json")
    data, json_errors = _read_json(root / relative)
    errors = list(json_errors)
    if not isinstance(data, list):
        if not json_errors:
            errors.append(finding("triggers.schema", relative, "trigger fixture must be a JSON array"))
        return errors

    cases = [case for case in data if isinstance(case, dict)]
    malformed = len(cases) != len(data)
    for case in cases:
        if (
            set(case) != TRIGGER_KEYS
            or not _nonempty_string(case.get("id"))
            or not _nonempty_string(case.get("query"))
            or type(case.get("should_trigger")) is not bool
            or not _nonempty_string(case.get("category"))
        ):
            malformed = True
    if malformed:
        errors.append(
            finding(
                "triggers.schema",
                relative,
                "each case must use exactly id/query/should_trigger/category with valid types",
            )
        )

    positive = [case for case in cases if case.get("should_trigger") is True]
    negative = [case for case in cases if case.get("should_trigger") is False]
    positive_categories = {
        case["category"].strip() for case in positive if _nonempty_string(case.get("category"))
    }
    negative_categories = {
        case["category"].strip() for case in negative if _nonempty_string(case.get("category"))
    }
    if len(positive) < MIN_TRIGGER_CASES_PER_SIDE or len(negative) < MIN_TRIGGER_CASES_PER_SIDE:
        errors.append(
            finding(
                "triggers.count",
                relative,
                f"need at least {MIN_TRIGGER_CASES_PER_SIDE} positive and negative cases",
            )
        )
    if (
        len(positive_categories) < MIN_TRIGGER_CATEGORIES_PER_SIDE
        or len(negative_categories) < MIN_TRIGGER_CATEGORIES_PER_SIDE
    ):
        errors.append(
            finding(
                "triggers.categories",
                relative,
                f"need at least {MIN_TRIGGER_CATEGORIES_PER_SIDE} categories on each side",
            )
        )
    if _duplicate_values(cases, "id"):
        errors.append(finding("triggers.duplicate-id", relative, "trigger ids must be unique"))
    if _duplicate_values(cases, "query"):
        errors.append(
            finding("triggers.duplicate-query", relative, "trigger queries must be unique")
        )
    return errors


def validate_repository(root: Path) -> list[dict[str, str]]:
    """Run every repository gate without modifying the supplied root."""
    root = root.resolve()
    validators = (
        validate_skill_frontmatter,
        validate_markdown_references,
        validate_plugin_mirror,
        validate_release_metadata,
        validate_active_identity,
        validate_trigger_cases,
    )
    errors: list[dict[str, str]] = []
    for validator in validators:
        errors.extend(validator(root))
    return sorted(errors, key=lambda item: (item["code"], item["path"], item["message"]))


def _print_human(errors: list[dict[str, str]]) -> None:
    if not errors:
        print("Paper2PPT repository validation: PASS")
        return
    print(f"Paper2PPT repository validation: FAIL ({len(errors)} errors)")
    for error in errors:
        print(f"- [{error['code']}] {error['path']}: {error['message']}")


def main(argv: list[str] | None = None, *, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the Paper2PPT repository.")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable report.")
    args = parser.parse_args(argv)
    validation_root = root if root is not None else Path(__file__).resolve().parents[1]
    errors = validate_repository(validation_root)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    else:
        _print_human(errors)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
