#!/usr/bin/env python3
"""Check slide evidence excerpts and numeric literals against page-indexed PDF text.

This is a deterministic provenance and literal-number check. It does not prove
that a paraphrased claim is semantically entailed by its evidence.
"""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any


NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_.])([+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][+\-]?\d+)?)"
    r"(?:\s*(%|percent(?:age)?(?:\s+points?)?|个百分点|百分点))?(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
CONTEXT_FIELDS = {"metric", "population", "sample", "unit", "score_range", "range"}
RESULT_KINDS = {"result", "results", "finding", "evaluation", "benchmark"}


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).replace("−", "-").replace("‐", "-")
    return re.sub(r"\s+", " ", value).strip().casefold()


def _decimal_value(value: Any) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    text = unicodedata.normalize("NFKC", str(value)).strip().replace("−", "-")
    text = text.replace(",", "").replace("，", "")
    if text.endswith("%"):
        text = text[:-1].strip()
    try:
        number = Decimal(text)
        return number if number.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _number_tokens(text: str) -> set[tuple[Decimal, str | None]]:
    normalized = unicodedata.normalize("NFKC", text).replace("−", "-")
    values: set[tuple[Decimal, str | None]] = set()
    for match in NUMBER_PATTERN.finditer(normalized):
        number = _decimal_value(match.group(1))
        if number is not None:
            suffix = normalize_text(match.group(2) or "")
            if suffix in {"percentage point", "percentage points", "percent point", "percent points", "个百分点", "百分点"}:
                unit_kind = "percentage_points"
            elif suffix:
                unit_kind = "percent"
            else:
                unit_kind = None
            values.add((number, unit_kind))
    return values


def _expected_number_unit(number: dict[str, Any]) -> str | None:
    """Keep percent and percentage-point callouts distinct from plain values."""
    value = unicodedata.normalize("NFKC", str(number.get("value", ""))).strip()
    unit = unicodedata.normalize("NFKC", str(number.get("unit", ""))).strip().casefold()
    if value.endswith("%") or unit in {"%", "percent", "percentage"}:
        return "percent"
    if unit in {"percentage point", "percentage points", "percent point", "percent points", "个百分点", "百分点"}:
        return "percentage_points"
    return None


def _source_pages(document: Any) -> tuple[dict[int, str], list[str]]:
    errors: list[str] = []
    if not isinstance(document, dict) or not isinstance(document.get("pages"), list):
        return {}, ["source index must contain a pages array"]
    pages: dict[int, str] = {}
    for index, item in enumerate(document["pages"], 1):
        if not isinstance(item, dict) or not isinstance(item.get("text"), str):
            errors.append(f"source page {index} must contain text")
            continue
        page = item.get("page", index)
        if not isinstance(page, int) or page < 1:
            errors.append(f"source page {index} has an invalid page number")
            continue
        if page in pages:
            errors.append(f"source page number {page} is duplicated")
            continue
        pages[page] = item["text"]
    return pages, errors


def _evidence_items(slide: dict[str, Any]) -> list[dict[str, Any]]:
    raw = slide.get("evidence")
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    excerpt = slide.get("evidence_excerpt")
    if isinstance(excerpt, str) and excerpt.strip():
        location = slide.get("source_location", {})
        if not isinstance(location, dict):
            location = {}
        return [{"excerpt": excerpt, "source_location": location}]
    return []


def _find_excerpt_pages(excerpt: str, pages: dict[int, str]) -> list[int]:
    normalized_excerpt = normalize_text(excerpt)
    if not normalized_excerpt:
        return []
    return [
        page_number
        for page_number, text in pages.items()
        if normalized_excerpt in normalize_text(text)
    ]


def audit_plan(plan: Any, source_index: Any) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    pages, page_errors = _source_pages(source_index)
    errors.extend(page_errors)
    if isinstance(plan, list):
        slides = plan
    elif isinstance(plan, dict):
        slides = plan.get("slides", plan.get("slide_plan"))
    else:
        slides = None
    if not isinstance(slides, list):
        return {
            "ok": False,
            "slides": 0,
            "numbers_checked": 0,
            "errors": [*errors, "slide plan must contain a slides array"],
            "warnings": warnings,
            "evidence_map": [],
        }

    evidence_map: list[dict[str, Any]] = []
    numbers_checked = 0
    for index, raw_slide in enumerate(slides, 1):
        if not isinstance(raw_slide, dict):
            errors.append(f"slide {index}: entry must be an object")
            continue
        title = str(raw_slide.get("title") or f"slide {index}")
        kind = str(raw_slide.get("kind", raw_slide.get("type", ""))).lower()
        claim = raw_slide.get("claim")
        is_result = kind in RESULT_KINDS or bool(claim)
        evidence = _evidence_items(raw_slide)
        slide_map: dict[str, Any] = {
            "slide": index,
            "title": title,
            "claim": claim,
            "source_label": raw_slide.get("source", raw_slide.get("sources")),
            "evidence": [],
            "numbers": [],
            "semantic_review_required": bool(is_result),
        }
        if is_result and not evidence:
            errors.append(f"{title}: missing a source excerpt in evidence/evidence_excerpt")

        for evidence_index, item in enumerate(evidence):
            excerpt = item.get("excerpt", item.get("text", ""))
            if not isinstance(excerpt, str) or not excerpt.strip():
                errors.append(f"{title}: evidence {evidence_index + 1} has no excerpt")
                continue
            matched_pages = _find_excerpt_pages(excerpt, pages)
            location = item.get("source_location", {})
            if not isinstance(location, dict):
                location = {}
            requested_page = item.get("page", location.get("page"))
            if not matched_pages:
                errors.append(f"{title}: evidence excerpt {evidence_index + 1} was not found in source text")
            elif requested_page is not None and requested_page not in matched_pages:
                errors.append(
                    f"{title}: evidence excerpt {evidence_index + 1} does not match cited page {requested_page}"
                )
            slide_map["evidence"].append(
                {
                    "evidence_summary": item.get("summary"),
                    "excerpt_sha256": hashlib.sha256(
                        normalize_text(excerpt).encode("utf-8")
                    ).hexdigest(),
                    "support_level": item.get("support_level", "direct"),
                    "source_location": {
                        **location,
                        **({"page": requested_page} if requested_page is not None else {}),
                        "matched_pages": matched_pages,
                    },
                }
            )

        numbers = raw_slide.get("numbers", raw_slide.get("numeric_claims", []))
        if isinstance(numbers, (str, int, float, dict)):
            numbers = [numbers]
        if not isinstance(numbers, list):
            errors.append(f"{title}: numbers must be an array")
            numbers = []
        for number_index, number in enumerate(numbers, 1):
            if not isinstance(number, dict):
                errors.append(f"{title}: number {number_index} must be an object with source evidence")
                continue
            keys = {str(key).lower() for key in number}
            if not keys & CONTEXT_FIELDS:
                errors.append(f"{title}: number {number_index} lacks metric/population/unit context")
            value = number.get("value")
            numeric_value = _decimal_value(value)
            evidence_index = number.get("evidence_index", 0)
            if numeric_value is None:
                errors.append(f"{title}: number {number_index} has an invalid numeric value")
                continue
            if not isinstance(evidence_index, int) or evidence_index < 0 or evidence_index >= len(evidence):
                errors.append(f"{title}: number {number_index} references missing evidence_index {evidence_index}")
                continue
            item = evidence[evidence_index]
            excerpt = item.get("excerpt", item.get("text", ""))
            excerpt_tokens = _number_tokens(excerpt if isinstance(excerpt, str) else "")
            match = (numeric_value, _expected_number_unit(number)) in excerpt_tokens
            if not match:
                errors.append(
                    f"{title}: number {number_index} value {value!r} is absent from its cited evidence excerpt"
                )
            else:
                numbers_checked += 1
            slide_map["numbers"].append(
                {
                    **number,
                    "status": "literal_match" if match else "literal_mismatch",
                    "evidence_index": evidence_index,
                }
            )
        evidence_map.append(slide_map)

    source = source_index.get("source", {}) if isinstance(source_index, dict) else {}
    return {
        "ok": not errors,
        "slides": len(evidence_map),
        "numbers_checked": numbers_checked,
        "source": source,
        "errors": errors,
        "warnings": warnings,
        "semantic_review_required": True,
        "evidence_map": evidence_map,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_index", type=Path, help="JSON produced by extract_source.py")
    parser.add_argument("slide_plan", type=Path, help="JSON slide plan")
    parser.add_argument("--output", type=Path, help="write evidence_map.json")
    parser.add_argument("--json", action="store_true", help="print the complete audit JSON")
    args = parser.parse_args(argv)
    try:
        source_index = json.loads(args.source_index.read_text(encoding="utf-8"))
        plan = json.loads(args.slide_plan.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        print(f"ERROR: cannot read JSON input: {error}", file=sys.stderr)
        return 2
    result = audit_plan(plan, source_index)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        state = "PASS" if result["ok"] else "FAIL"
        print(
            f"Evidence audit {state}: {result['slides']} slides, "
            f"{result['numbers_checked']} numeric literals checked, "
            f"{len(result['errors'])} errors"
        )
        for error in result["errors"]:
            print(f"ERROR {error}")
        if args.output:
            print(f"Evidence map: {args.output}")
        print("Semantic claim support still requires content review.")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
