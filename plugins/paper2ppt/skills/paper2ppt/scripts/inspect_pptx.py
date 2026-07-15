#!/usr/bin/env python3
"""Inspect an editable PPTX package and report structural QA findings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any
import zipfile


EMU_PER_INCH = 914400
BLEED_LIMIT_PERCENT = 1.0
SLIDE_PART = re.compile(r"ppt/slides/slide\d+\.xml$")
NOTES_PART = re.compile(r"ppt/notesSlides/notesSlide\d+\.xml$")


def _empty_result(path: Path) -> dict[str, Any]:
    return {
        "ok": False,
        "file": str(path.resolve(strict=False)),
        "slides": 0,
        "media": 0,
        "notes_slides": 0,
        "out_of_bounds": [],
        "warnings": [],
        "errors": [],
    }


def _package_counts(path: Path) -> tuple[int, int, int]:
    with zipfile.ZipFile(path) as package:
        names = [entry.filename for entry in package.infolist() if not entry.is_dir()]
    slides = sum(bool(SLIDE_PART.fullmatch(name)) for name in names)
    media = sum(name.startswith("ppt/media/") for name in names)
    notes = sum(bool(NOTES_PART.fullmatch(name)) for name in names)
    return slides, media, notes


def _notes_message(slides: list[int]) -> str:
    label = "Slide" if len(slides) == 1 else "Slides"
    verb = "has" if len(slides) == 1 else "have"
    numbers = ", ".join(str(number) for number in slides)
    return f"{label} {numbers} {verb} no meaningful speaker notes."


def _overflow_finding(
    slide_number: int,
    shape: Any,
    slide_width: int,
    slide_height: int,
) -> dict[str, Any] | None:
    left = int(shape.left)
    top = int(shape.top)
    width = int(shape.width)
    height = int(shape.height)
    right = left + width
    bottom = top + height

    overflows = {
        "left": max(0, -left),
        "right": max(0, right - slide_width),
        "top": max(0, -top),
        "bottom": max(0, bottom - slide_height),
    }
    overflows = {side: amount for side, amount in overflows.items() if amount > 0}
    if not overflows:
        return None

    raw_percentages = {
        side: amount
        / (slide_width if side in {"left", "right"} else slide_height)
        * 100
        for side, amount in overflows.items()
    }
    percentages = {
        side: round(percent, 6) for side, percent in raw_percentages.items()
    }
    severity = (
        "error"
        if any(percent > BLEED_LIMIT_PERCENT for percent in raw_percentages.values())
        else "warning"
    )
    return {
        "slide": slide_number,
        "shape": shape.name or f"shape {shape.shape_id}",
        "shape_id": int(shape.shape_id),
        "severity": severity,
        "sides": list(percentages),
        "overflow_percent": percentages,
        "action": "Move or resize the shape so it stays within the slide canvas.",
    }


def _finding_message(finding: dict[str, Any]) -> str:
    details = ", ".join(
        f"{side} {finding['overflow_percent'][side]:.6g}%"
        for side in finding["sides"]
    )
    if finding["severity"] == "warning":
        return (
            f"Slide {finding['slide']} shape '{finding['shape']}' has possible "
            f"intentional bleed ({details}); verify it visually."
        )
    return (
        f"Slide {finding['slide']} shape '{finding['shape']}' is materially "
        f"outside the canvas ({details}). {finding['action']}"
    )


def inspect_pptx(
    path: Path, *, require_notes: bool = False
) -> tuple[dict[str, Any], tuple[int, int] | None]:
    """Return a stable structural result and slide dimensions in EMU."""
    result = _empty_result(path)
    if not path.exists():
        result["errors"].append(f"Input PPTX does not exist: {result['file']}")
        return result, None
    if not path.is_file():
        result["errors"].append(f"Input PPTX is not a file: {result['file']}")
        return result, None

    try:
        slides, media, notes = _package_counts(path)
    except (OSError, zipfile.BadZipFile):
        result["errors"].append(
            "Input is not a readable ZIP-based PPTX package."
        )
        return result, None
    result["slides"] = slides
    result["media"] = media
    result["notes_slides"] = notes

    try:
        from pptx import Presentation

        presentation = Presentation(path)
    except Exception as error:  # python-pptx exposes several package exceptions
        result["errors"].append(
            "The PPTX package could not be reopened as a presentation: "
            f"{type(error).__name__}: {error}"
        )
        return result, None

    slide_width = int(presentation.slide_width)
    slide_height = int(presentation.slide_height)
    if len(presentation.slides) != slides:
        result["errors"].append(
            "Package slide count does not match the reopened presentation "
            f"({slides} package parts vs {len(presentation.slides)} slides)."
        )

    missing_notes: list[int] = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        meaningful_notes = False
        if slide.has_notes_slide:
            text_frame = slide.notes_slide.notes_text_frame
            meaningful_notes = bool(
                text_frame is not None and text_frame.text.strip()
            )
        if not meaningful_notes:
            missing_notes.append(slide_number)

        for shape in slide.shapes:
            try:
                finding = _overflow_finding(
                    slide_number, shape, slide_width, slide_height
                )
            except (AttributeError, TypeError, ValueError):
                result["warnings"].append(
                    f"Slide {slide_number} shape '{getattr(shape, 'name', 'unknown')}' "
                    "has unreadable bounds; inspect it manually."
                )
                continue
            if finding is None:
                continue
            result["out_of_bounds"].append(finding)
            message = _finding_message(finding)
            if finding["severity"] == "error":
                result["errors"].append(message)
            else:
                result["warnings"].append(message)

    if missing_notes:
        message = _notes_message(missing_notes)
        if require_notes:
            result["errors"].append(message)
        else:
            result["warnings"].append(message)

    result["ok"] = not result["errors"]
    return result, (slide_width, slide_height)


def _format_dimensions(dimensions: tuple[int, int] | None) -> str:
    if dimensions is None:
        return "unavailable"
    width, height = dimensions
    return (
        f"{width / EMU_PER_INCH:.2f} x {height / EMU_PER_INCH:.2f} in "
        f"({width} x {height} EMU)"
    )


def markdown_report(
    result: dict[str, Any], dimensions: tuple[int, int] | None
) -> str:
    lines = [
        "# Paper2PPT structural QA report",
        "",
        f"- File: `{result['file']}`",
        f"- Status: {'pass' if result['ok'] else 'fail'}",
        f"- Slides: {result['slides']}",
        f"- Media parts: {result['media']}",
        f"- Notes slide parts: {result['notes_slides']}",
        f"- Slide dimensions: {_format_dimensions(dimensions)}",
        "",
        "This report covers structural checks only; content QA and rendered visual "
        "QA remain separate gates.",
        "",
        "## Bounds findings",
        "",
    ]
    if result["out_of_bounds"]:
        for finding in result["out_of_bounds"]:
            details = ", ".join(
                f"{side} {finding['overflow_percent'][side]:.6g}%"
                for side in finding["sides"]
            )
            lines.append(
                f"- Slide {finding['slide']}, `{finding['shape']}` "
                f"({finding['severity']}): outside on {details}. "
                f"{finding['action']}"
            )
    else:
        lines.append("- None.")

    for title, key in (("Warnings", "warnings"), ("Errors", "errors")):
        lines.extend(["", f"## {title}", ""])
        if result[key]:
            lines.extend(f"- {message}" for message in result[key])
        else:
            lines.append("- None.")

    lines.extend(
        [
            "",
            "## Next action",
            "",
            (
                "- Proceed to content QA and rendered visual QA."
                if result["ok"]
                else "- Correct every error, regenerate the PPTX, and rerun this inspector."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def _human_summary(result: dict[str, Any]) -> str:
    status = "PASS" if result["ok"] else "FAIL"
    lines = [
        f"Paper2PPT structural QA: {status}",
        f"File: {result['file']}",
        f"Slides: {result['slides']}; media: {result['media']}; "
        f"notes parts: {result['notes_slides']}",
    ]
    lines.extend(f"Warning: {message}" for message in result["warnings"])
    lines.extend(f"Error: {message}" for message in result["errors"])
    return "\n".join(lines)


def _write_report(
    report_path: Path,
    result: dict[str, Any],
    dimensions: tuple[int, int] | None,
) -> None:
    if not report_path.parent.is_dir():
        raise OSError(
            f"report parent directory does not exist: {report_path.parent}"
        )
    report_path.write_text(
        markdown_report(result, dimensions), encoding="utf-8", newline="\n"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inspect an editable PPTX package for structural QA issues."
    )
    parser.add_argument("deck", type=Path, help="PPTX file to inspect")
    parser.add_argument(
        "--require-notes",
        action="store_true",
        help="Fail when any slide lacks meaningful speaker-note text.",
    )
    parser.add_argument(
        "--json", action="store_true", help="Print the stable result as JSON."
    )
    parser.add_argument(
        "--report", type=Path, help="Write a deterministic Markdown QA report."
    )
    args = parser.parse_args(argv)

    result, dimensions = inspect_pptx(
        args.deck, require_notes=args.require_notes
    )
    if args.report is not None:
        try:
            _write_report(args.report, result, dimensions)
        except OSError as error:
            result["errors"].append(f"Could not write QA report: {error}")
            result["ok"] = False

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(_human_summary(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
