from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from evidence_audit import audit_plan
from extract_source import extract_source, write_json_atomic


class EvidenceAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = {
            "schema_version": 1,
            "source": {"file_name": "paper.pdf", "sha256": "fixture-hash", "page_count": 2},
            "pages": [
                {"page": 1, "text": "The benchmark includes 15,095 candidate queries."},
                {"page": 2, "text": "The model score was 0.789 on 800 evaluation queries."},
            ],
        }

    @staticmethod
    def result_slide(value: int | float, excerpt: str, page: int = 1) -> dict:
        return {
            "title": "Benchmark scale",
            "kind": "result",
            "claim": "The benchmark contains candidate queries",
            "source": "Methods, p. 1",
            "evidence": [
                {"excerpt": excerpt, "source_location": {"page": page, "section": "Methods"}}
            ],
            "numbers": [
                {
                    "value": value,
                    "metric": "candidate queries",
                    "population": "benchmark",
                    "unit": "queries",
                    "evidence_index": 0,
                }
            ],
        }

    def test_correct_number_and_page_are_traced(self) -> None:
        result = audit_plan(
            {"slides": [self.result_slide(15095, "The benchmark includes 15,095 candidate queries.")]},
            self.source,
        )
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["numbers_checked"], 1)
        evidence = result["evidence_map"][0]["evidence"][0]
        self.assertEqual(evidence["source_location"]["matched_pages"], [1])
        self.assertEqual(result["source"]["sha256"], "fixture-hash")

    def test_wrong_number_is_rejected_even_with_context(self) -> None:
        result = audit_plan(
            {"slides": [self.result_slide(15096, "The benchmark includes 15,095 candidate queries.")]},
            self.source,
        )
        self.assertFalse(result["ok"])
        self.assertIn("absent from its cited evidence excerpt", result["errors"][0])

    def test_percent_and_plain_number_are_not_interchangeable(self) -> None:
        source = {
            "pages": [{"page": 1, "text": "The measured improvement was 5%."}],
        }
        plan = {
            "slides": [
                {
                    "title": "Improvement",
                    "kind": "result",
                    "claim": "The improvement is five units",
                    "evidence": [
                        {
                            "excerpt": "The measured improvement was 5%.",
                            "source_location": {"page": 1},
                        }
                    ],
                    "numbers": [
                        {
                            "value": 5,
                            "metric": "improvement",
                            "population": "study",
                            "unit": "units",
                            "evidence_index": 0,
                        }
                    ],
                }
            ]
        }
        result = audit_plan(plan, source)
        self.assertFalse(result["ok"])
        self.assertTrue(any("absent from its cited evidence excerpt" in error for error in result["errors"]))

    def test_percent_unit_matches_source_percent_literal(self) -> None:
        source = {
            "pages": [{"page": 1, "text": "The measured improvement was 5%."}],
        }
        slide = self.result_slide(5, "The measured improvement was 5%.")
        slide["numbers"][0]["unit"] = "%"
        result = audit_plan({"slides": [slide]}, source)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["numbers_checked"], 1)

    def test_percentage_points_are_a_percent_unit(self) -> None:
        source = {
            "pages": [{"page": 1, "text": "The measured improvement was 5 percentage points."}],
        }
        slide = self.result_slide(5, "The measured improvement was 5 percentage points.")
        slide["numbers"][0]["unit"] = "percentage points"
        result = audit_plan({"slides": [slide]}, source)
        self.assertTrue(result["ok"], result["errors"])

    def test_percent_and_percentage_points_are_not_interchangeable(self) -> None:
        source = {
            "pages": [{"page": 1, "text": "The measured improvement was 5%."}],
        }
        slide = self.result_slide(5, "The measured improvement was 5%.")
        slide["numbers"][0]["unit"] = "percentage points"
        result = audit_plan({"slides": [slide]}, source)
        self.assertFalse(result["ok"])

    def test_wrong_cited_page_is_rejected(self) -> None:
        result = audit_plan(
            {"slides": [self.result_slide(15095, "The benchmark includes 15,095 candidate queries.", page=2)]},
            self.source,
        )
        self.assertFalse(result["ok"])
        self.assertTrue(any("does not match cited page" in error for error in result["errors"]))

    def test_result_slide_without_verbatim_evidence_is_rejected(self) -> None:
        result = audit_plan(
            {"slides": [{"title": "Result", "kind": "result", "claim": "A claim"}]},
            self.source,
        )
        self.assertFalse(result["ok"])
        self.assertTrue(any("missing a source excerpt" in error for error in result["errors"]))

    def test_pdf_extraction_captures_page_text_and_hash(self) -> None:
        try:
            import pymupdf
        except ImportError:
            self.skipTest("PyMuPDF is unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            pdf_path = root / "tiny.pdf"
            document = pymupdf.open()
            page = document.new_page()
            page.insert_text((72, 72), "The measured value is 43.9 percent.")
            document.save(pdf_path)
            document.close()
            extracted = extract_source(pdf_path)
            self.assertEqual(extracted["source"]["page_count"], 1)
            self.assertEqual(len(extracted["source"]["sha256"]), 64)
            self.assertIn("43.9 percent", extracted["pages"][0]["text"])

            output = root / "source_index.json"
            write_json_atomic(output, extracted)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), extracted)

    def test_evidence_audit_cli_emits_json_and_nonzero_for_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.json"
            plan = root / "plan.json"
            source.write_text(json.dumps(self.source), encoding="utf-8")
            plan.write_text(
                json.dumps({"slides": [self.result_slide(999, "The benchmark includes 15,095 candidate queries.")]}),
                encoding="utf-8",
            )
            completed = subprocess.run(
                [sys.executable, str(Path(__file__).parents[1] / "scripts" / "evidence_audit.py"),
                 str(source), str(plan), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 1)
            self.assertFalse(json.loads(completed.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
