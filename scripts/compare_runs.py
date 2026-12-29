#!/usr/bin/env python3
"""Compare observable artifacts without claiming that provenance proves independence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

import yaml
from pptx import Presentation


def summarize(directory: Path) -> dict:
    deck = directory / "presentation.pptx"
    if not deck.is_file():
        deck = directory / "presentation_zh.pptx"
    presentation = Presentation(deck)
    config_path = directory / "run_config.yaml"
    run = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.is_file() else {}
    details = []
    for number, slide in enumerate(presentation.slides, 1):
        text = "\n".join(shape.text for shape in slide.shapes if shape.has_text_frame)
        notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        details.append({"slide": number, "text_characters": len(text), "notes_characters": len(notes), "native_tables": sum(int(s.has_table) for s in slide.shapes), "native_charts": sum(int(s.has_chart) for s in slide.shapes), "pictures": sum(int(s.shape_type == 13) for s in slide.shapes)})
    return {"file_name": deck.name, "pptx_sha256": hashlib.sha256(deck.read_bytes()).hexdigest(), "slides": len(details), "notes_characters": sum(s["notes_characters"] for s in details), "source_sha256": run.get("source", {}).get("sha256"), "sharing": run.get("sharing"), "provenance": run.get("provenance", {}), "plan_sha256": run.get("plan_sha256"), "details": details}


def compare(a: Path, b: Path) -> dict:
    left, right = summarize(a), summarize(b)
    concerns = []
    for name, item in (("A", left), ("B", right)):
        if not item["provenance"].get("skill_sha256") or not item["plan_sha256"]:
            concerns.append(f"{name} lacks a skill fingerprint or final plan fingerprint")
    if not left["source_sha256"] or left["source_sha256"] != right["source_sha256"]:
        concerns.append("Source identity is missing or differs")
    if left["sharing"] != right["sharing"]:
        concerns.append("Sharing configurations differ")
    if left["pptx_sha256"] == right["pptx_sha256"]:
        concerns.append("The two PPTX files are identical")
    if left["provenance"].get("skill_sha256") == right["provenance"].get("skill_sha256"):
        concerns.append("Skill fingerprints are identical or missing")
    if left["plan_sha256"] and left["plan_sha256"] == right["plan_sha256"]:
        concerns.append("Final plan fingerprints are identical")
    return {"A": left, "B": right, "provenance_concerns": concerns, "independence": "not_proven_by_artifact_checks", "winner": None, "review_required": ["Compare claims and numeric fidelity against the paper", "Inspect rendered pages for legibility, crop integrity and narrative", "Assess speaker notes against the selected duration", "Record strengths and weaknesses of both versions, including any regression"], "caution": "Fewer words, more notes or a new hash alone do not prove better quality or an independent execution. Original upstream Skill has no run_config contract, so retain its clean checkout, input prompt and execution log separately. Never relabel a previous script or PPTX as a new Skill run."}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = compare(args.a, args.b)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Artifact measurements saved. Scientific and visual comparison still required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
