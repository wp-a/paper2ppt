#!/usr/bin/env python3
"""Audit a paper-to-slide plan for evidence, metric, and readability gaps.

The input is a JSON file with either a top-level ``slides`` array or a raw
array.  Each slide may contain ``claim``, ``evidence_shown``, ``source``,
``limit``, ``chart_type``, ``claim_type``, ``numbers``, and ``visual``.

The command exits with status 1 when errors are found and status 0 otherwise.
Warnings are printed for useful checks that cannot be proven from the plan.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


RESULT_KINDS = {"result", "results", "finding", "evaluation", "benchmark"}
RANK_WORDS = {"rank", "ranking", "leaderboard", "排名", "top"}
PERFORMANCE_WORDS = {"performance", "score", "accuracy", "f1", "auc", "best", "worst", "hardest", "表现", "分数", "性能", "最好", "最差", "最难", "差异"}
DIST_WORDS = {"distribution", "histogram", "breakdown", "composition", "分布", "构成", "占比"}


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return " ".join(as_text(v) for v in value)
    if isinstance(value, dict):
        return " ".join(f"{k} {as_text(v)}" for k, v in value.items())
    return str(value)


def has_any(text: str, words: set[str]) -> bool:
    lowered = text.lower()
    return any(word.lower() in lowered for word in words)


def get_slides(document: Any) -> list[dict[str, Any]]:
    if isinstance(document, list):
        return [item for item in document if isinstance(item, dict)]
    if isinstance(document, dict):
        slides = document.get("slides", document.get("slide_plan", []))
        if isinstance(slides, list):
            return [item for item in slides if isinstance(item, dict)]
    raise ValueError("JSON must contain a slides array")


def number_has_context(item: Any) -> bool:
    if isinstance(item, dict):
        keys = {str(k).lower() for k in item}
        return bool(keys & {"metric", "population", "sample", "unit", "score_range", "range"})
    return False


def check_slide(index: int, slide: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    title = as_text(slide.get("title")) or f"slide {index}"
    kind = as_text(slide.get("kind", slide.get("type", ""))).lower()
    claim = as_text(slide.get("claim"))
    evidence = as_text(slide.get("evidence_shown", slide.get("evidence")))
    source = as_text(slide.get("source", slide.get("sources")))
    limit = as_text(slide.get("limit", slide.get("limitations")))
    notes = as_text(slide.get("notes", slide.get("speaker_notes")))

    is_result = kind in RESULT_KINDS or bool(claim)
    if is_result:
        for field, value in (("claim", claim), ("evidence_shown", evidence), ("source", source), ("limit", limit), ("speaker_notes", notes)):
            if not value:
                errors.append(f"{title}: missing {field}")

    numbers = slide.get("numbers", slide.get("numeric_claims", []))
    if isinstance(numbers, (str, int, float)):
        numbers = [numbers]
    if numbers:
        if not isinstance(numbers, list):
            errors.append(f"{title}: numbers must be an array")
        else:
            for pos, number in enumerate(numbers, 1):
                if not number_has_context(number):
                    errors.append(f"{title}: number {pos} lacks metric, population, unit, or score_range")

    chart = as_text(slide.get("chart_type", slide.get("visual_type", ""))).lower()
    claim_type = as_text(slide.get("claim_type", "")).lower()
    combined = f"{claim} {claim_type}"
    if chart and has_any(chart, DIST_WORDS) and has_any(combined, PERFORMANCE_WORDS):
        errors.append(f"{title}: distribution chart cannot support a performance claim")
    if chart and has_any(chart, {"ranking", "leaderboard", "bar_rank"}) and not has_any(combined, RANK_WORDS):
        warnings.append(f"{title}: ranking chart should state the ranking claim explicitly")

    if has_any(f"{title} {claim} {evidence}", RANK_WORDS) and re.search(r"\btop\s*\d+\b|top\s*\d+\s+of\s+\d+|前\s*\d+", f"{title} {claim} {evidence}", re.I):
        rank_text = f"{title} {claim} {evidence}"
        if not re.search(r"top\s*\d+\s+of\s+\d+|前\s*\d+\s*(?:/|的)\s*\d+|\d+\s*/\s*\d+", rank_text, re.I):
            errors.append(f"{title}: truncated ranking must say Top N of M")

    visual = slide.get("visual", {})
    if isinstance(visual, dict):
        width = visual.get("width")
        height = visual.get("height")
        if width is not None and height is not None:
            try:
                if float(width) < 4.5 or float(height) < 2.4:
                    errors.append(f"{title}: primary visual is below 4.5 x 2.4 inches")
            except (TypeError, ValueError):
                warnings.append(f"{title}: visual dimensions are not numeric")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="slide plan JSON")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="emit a machine-readable report")
    args = parser.parse_args()
    try:
        document = json.loads(args.plan.read_text(encoding="utf-8"))
        slides = get_slides(document)
    except Exception as exc:
        print(f"ERROR: cannot read slide plan: {exc}", file=sys.stderr)
        return 2
    errors: list[str] = []
    warnings: list[str] = []
    for index, slide in enumerate(slides, 1):
        slide_errors, slide_warnings = check_slide(index, slide)
        errors.extend(slide_errors)
        warnings.extend(slide_warnings)
    if args.json:
        print(json.dumps({"slides": len(slides), "errors": errors, "warnings": warnings}, ensure_ascii=False, indent=2))
    else:
        for message in errors:
            print(f"ERROR {message}")
        for message in warnings:
            print(f"WARN  {message}")
        print(f"Audited {len(slides)} slides: {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
