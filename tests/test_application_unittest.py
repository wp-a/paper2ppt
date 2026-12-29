"""Deterministic tests using synthetic papers, no keys or network access needed."""
from __future__ import annotations

from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import pymupdf
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
import yaml

from paper2ppt_app.config import SharingConfig, recommended_slides
from paper2ppt_app.model import ChatClient, parse_json
from paper2ppt_app.pipeline import generate, prepare, finalize
from paper2ppt_app.planning import ROUTES, chunks, rank_evidence
from paper2ppt_app.rendering import render_deck, safe_theme
from paper2ppt_app.sources import extract_documents, resolve_pdf, write_json
from paper2ppt_app.validation import validate_plan
from compare_runs import compare
from evidence_audit import _number_tokens, _decimal_value

TEXT = "The study predicts visitor interest. Official records omit audience preference. The method combines image and text. The test score is 0.8. Model A scored 0.7. The dataset has 20 samples. External validation is missing."


def fixture_source():
    return {"source": {"id": "paper", "file_name": "synthetic.pdf", "sha256": "fixture"}, "documents": [{"id": "paper", "page_count": 1}], "pages": [{"page": 1, "document": "paper", "document_page": 1, "text": TEXT, "links": []}], "empty_text_pages": []}


def evidence():
    return [{"excerpt": TEXT, "summary": "Synthetic study setup and outcomes.", "source_location": {"page": 1}, "support_level": "direct"}]


def number(value):
    return {"value": value, "metric": "test score", "population": "test set", "score_range": "zero to one", "evidence_index": 0}


def fixture_plan():
    common = {"layout": "text", "bullets": ["Use image and text jointly"], "claim": "The method combines image and text", "evidence": evidence(), "evidence_ids": ["E0001"], "evidence_shown": "The source describes image and text input", "source": "Paper, PDF page one", "limit": "External validation is missing", "speaker_notes": "Explain the joint input and its evaluation boundary."}
    return {"paper_type": "method", "title": "Synthetic research", "selection": [{"evidence_id": "E0001", "decision": "keep", "reason": "Necessary to understand the method and main outcome"}], "slides": [
        {"title": "Synthetic research", "kind": "cover", "layout": "text", "bullets": ["A synthetic test fixture"], "speaker_notes": "Introduce the synthetic study.", "source": "Synthetic paper"},
        {**deepcopy(common), "title": "Official records omit audience preference", "kind": "context", "role": "problem"},
        {**deepcopy(common), "title": "The test score reaches 0.8", "kind": "result", "role": "finding", "layout": "metrics", "metrics": [{"label": "Test score", "value": "0.8", "unit": ""}], "numbers": [number(.8)]},
        {**deepcopy(common), "title": "Joint inputs warrant external validation", "kind": "summary", "role": "takeaways", "bullets": ["Joint image and text inputs", "Evaluation supports the reported setting", "External validation remains open"]},
    ]}


def make_pdf(path, text=TEXT):
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_textbox((40, 40, 550, 750), text, fontsize=12)
        doc.save(path)


class ConfigurationTests(unittest.TestCase):
    def test_defaults_and_language_split(self):
        config = SharingConfig(slide_language="en", notes_language="zh")
        self.assertEqual(config.slide_cap, 12)
        self.assertFalse(config.separate_notes)
        self.assertEqual(config.validate(), [])

    def test_page_recommendations_and_warning(self):
        for duration, expected in ((10, (7, 9)), (20, (10, 12)), (30, (13, 16))):
            self.assertEqual(recommended_slides(duration), expected)
        self.assertTrue(SharingConfig(duration_minutes=30).validate())

    def test_invalid_choices(self):
        for values in ({"slide_cap": 0}, {"duration_minutes": float("nan")}, {"discussion": "other"}, {"notes_language": "auto"}, {"slide_cap": 4, "discussion": "qa"}, {"appendix": "false"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                SharingConfig(**values).validate()

    def test_all_paper_types_have_flexible_routes(self):
        self.assertEqual(set(ROUTES), {"benchmark", "method", "dataset", "system", "theory", "survey", "application"})
        self.assertNotIn("supported_remedy", ROUTES["theory"])

    def test_rank_does_not_discard_evidence(self):
        items = [{"claim": "minor", "relevance": {"conclusion": 0}}, {"claim": "main", "relevance": {"conclusion": 5}}]
        ranked = rank_evidence(items, SharingConfig())
        self.assertEqual(len(ranked), 2)
        self.assertEqual(ranked[0]["claim"], "main")


class PlanTests(unittest.TestCase):
    def test_invalid_shapes_return_actionable_errors(self):
        for field, value in (("bullets", None), ("numbers", {}), ("metrics", ["wrong"]), ("evidence", [{"excerpt": "x", "source_location": None}]), ("chart", {"categories": [], "series": [None]})):
            plan = fixture_plan()
            plan["slides"][2][field] = value
            with self.subTest(field=field):
                self.assertFalse(validate_plan(plan, fixture_source(), SharingConfig())["ok"])
        self.assertFalse(validate_plan([], fixture_source(), SharingConfig())["ok"])

    def test_chinese_adjacent_numbers_are_checked(self):
        plan = fixture_plan()
        plan["slides"][2]["speaker_notes"] = "这次使用999条样本。"
        self.assertTrue(any("999" in error for error in self.check_errors(plan)))
        self.assertTrue(_number_tokens("共800条样本"))

    def test_displayed_percent_cannot_reuse_plain_number_evidence(self):
        plan = fixture_plan()
        plan["slides"][2]["metrics"][0]["unit"] = "%"
        self.check_errors(plan)

    def test_percentage_points_and_nonfinite_numbers(self):
        self.assertNotEqual(_number_tokens("提升2个百分点"), _number_tokens("提升2%"))
        for value in ("NaN", "Infinity", float("inf")):
            self.assertIsNone(_decimal_value(value))

    def test_overlong_text_and_duplicate_selection_are_blocked(self):
        plan = fixture_plan()
        plan["slides"][1]["bullets"] = ["详细内容" * 30]
        self.check_errors(plan)
        plan = fixture_plan()
        plan["selection"].append(deepcopy(plan["selection"][0]))
        self.check_errors(plan)

    def check_errors(self, plan):
        result = validate_plan(plan, fixture_source(), SharingConfig())
        self.assertFalse(result["ok"])
        return result["errors"]

    def test_valid_plan(self):
        self.assertTrue(validate_plan(fixture_plan(), fixture_source(), SharingConfig())["ok"])

    def test_unregistered_number_in_visible_metric_is_blocked(self):
        plan = fixture_plan()
        plan["slides"][2]["metrics"][0]["value"] = "0.99"
        self.assertTrue(any("0.99" in error for error in self.check_errors(plan)))

    def test_wrong_registered_number_is_blocked(self):
        plan = fixture_plan()
        plan["slides"][2]["numbers"][0]["value"] = .99
        self.check_errors(plan)

    def test_wrong_source_page_is_blocked(self):
        plan = fixture_plan()
        plan["slides"][2]["evidence"][0]["source_location"]["page"] = 2
        self.check_errors(plan)

    def test_external_fact_is_blocked(self):
        plan = fixture_plan()
        plan["slides"][2]["evidence"][0]["excerpt"] = "A reference deck contains a different result."
        self.check_errors(plan)

    def test_optional_pages_are_enforced(self):
        plan = fixture_plan()
        plan["slides"].append({"title": "Questions", "kind": "discussion", "layout": "text", "speaker_notes": "Invite questions", "discussion_mode": "qa"})
        self.check_errors(plan)
        self.assertTrue(validate_plan(plan, fixture_source(), SharingConfig(discussion="qa"))["ok"])

    def test_unverified_resource_link_is_blocked(self):
        plan = fixture_plan()
        plan["slides"].append({"title": "Resources", "kind": "resources", "layout": "text", "speaker_notes": "Offer source links", "links": [{"label": "code", "url": "https://example.org/invented"}]})
        result = validate_plan(plan, fixture_source(), SharingConfig(resource_links=True))
        self.assertFalse(result["ok"])

    def test_omitted_claim_cannot_appear(self):
        plan = fixture_plan()
        plan["selection"][0]["decision"] = "omit"
        self.check_errors(plan)

    def test_figure_crop_and_source_are_checked(self):
        plan = fixture_plan()
        plan["slides"][2].update(layout="figure", figure={"page": 1, "document": "paper", "crop": [0, 0, 2, 1]})
        self.check_errors(plan)

    def test_cap_is_enforced(self):
        plan = fixture_plan()
        plan["slides"].insert(2, deepcopy(plan["slides"][1]))
        self.assertFalse(validate_plan(plan, fixture_source(), SharingConfig(slide_cap=4))["ok"])

    def test_timing_is_estimated_from_notes_not_claimed_by_model(self):
        plan = fixture_plan()
        for slide in plan["slides"]:
            slide["estimated_seconds"] = 9999
        result = validate_plan(plan, fixture_source(), SharingConfig())
        self.assertLess(result["estimated_notes_minutes"], 2)
        self.assertTrue(result["warnings"])


class ModelTests(unittest.TestCase):
    def test_json_parsing_and_plaintext_failure(self):
        self.assertEqual(parse_json('{"ok":true}'), {"ok": True})
        with self.assertRaises((ValueError, json.JSONDecodeError)):
            parse_json("I think the answer is ...")

    def test_no_insecure_remote_credentials(self):
        for url in ("http://example.org/v1", "https://secret@example.org/v1", "https://example.org/v1?key=secret"):
            with self.assertRaises(ValueError):
                ChatClient(url, "test", "secret")
        ChatClient("http://localhost:8000/v1", "test")

    def test_chat_request_uses_only_selected_provider(self):
        result = {"choices": [{"message": {"content": '{"ok":true}'}, "finish_reason": "stop"}]}
        client = ChatClient("https://example.org/v1", "chosen-model", "test-secret")
        with patch("paper2ppt_app.model.urlopen", return_value=io.BytesIO(json.dumps(result).encode())) as connection:
            self.assertEqual(client.json("Return JSON", {"source": "Synthetic"}), {"ok": True})
            request = connection.call_args.args[0]
            self.assertEqual(request.full_url, "https://example.org/v1/chat/completions")
            self.assertNotIn("test-secret", request.data.decode())

    def test_request_budget(self):
        with self.assertRaises(RuntimeError):
            ChatClient("https://example.org/v1", "test", max_calls=0).json("", {})


class PipelineTests(unittest.TestCase):
    def test_arxiv_identifier_and_reordered_html_metadata(self):
        class Response(io.BytesIO):
            url = "https://example.org/article"
        with patch("paper2ppt_app.sources.urlopen", return_value=Response(b"%PDF-test")) as connection:
            resolve_pdf("arXiv:2601.12345v2", self.root / "download.pdf")
            self.assertEqual(connection.call_args.args[0].full_url, "https://arxiv.org/pdf/2601.12345v2")
        html = b"<meta content='/open.pdf' name='citation_pdf_url'>"
        with patch("paper2ppt_app.sources.urlopen", side_effect=[Response(html), Response(b"%PDF-test")]) as connection:
            resolve_pdf("https://example.org/article", self.root / "article.pdf")
            self.assertEqual(connection.call_args.args[0].full_url, "https://example.org/open.pdf")

    def test_reference_mode_is_honored_in_agent_handoff(self):
        from PIL import Image
        reference = self.root / "reference.png"
        Image.new("RGB", (16, 16), "white").save(reference)
        for mode in ("visual", "narrative", "none"):
            state = prepare(str(self.paper), self.root / mode, SharingConfig(reference_mode=mode), reference=str(reference), progress=lambda _: None)
            self.assertEqual(bool(state["request"]["reference_images"]), mode == "visual")
            self.assertEqual(state["request"]["reference_structure"] is not None, mode == "narrative")

    def test_offline_selection_must_cover_saved_candidates(self):
        prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)
        write_json(self.output / ".work/slide_plan.json", fixture_plan())
        write_json(self.output / ".work/claim_index.json", {"evidence": [{**evidence()[0], "id": "E0001"}, {**evidence()[0], "id": "E0002"}]})
        with self.assertRaises(ValueError):
            finalize(self.output, progress=lambda _: None)
        self.assertFalse((self.output / "presentation.pptx").exists())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="paper2ppt-test-")
        self.root = Path(self.temp.name)
        self.paper = self.root / "synthetic.pdf"
        make_pdf(self.paper)
        self.output = self.root / "run"

    def tearDown(self):
        self.temp.cleanup()

    def test_document_ids_distinguish_supplements(self):
        index = extract_documents([self.paper, self.paper], self.root / "index")
        self.assertEqual([p["page"] for p in index["pages"]], [1, 2])
        self.assertEqual(index["pages"][1]["document_page"], 1)
        self.assertEqual(index["pages"][1]["document"], "supplement-1")

    def test_existing_run_is_never_reused(self):
        prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)
        with self.assertRaises(ValueError):
            prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)

    def test_complete_editable_deck_and_notes(self):
        prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)
        write_json(self.output / ".work/slide_plan.json", fixture_plan())
        with patch("paper2ppt_app.pipeline.render_previews", return_value={"status": "unavailable"}):
            target = finalize(self.output, progress=lambda _: None)
        presentation = Presentation(target)
        self.assertEqual(len(presentation.slides), 4)
        self.assertTrue(all(s.has_notes_slide and s.notes_slide.notes_text_frame.text for s in presentation.slides))
        self.assertGreater(sum(s.has_text_frame for slide in presentation.slides for s in slide.shapes), 10)
        for name in ("evidence_map.json", "run_config.yaml", "content_selection.json", "qa_report.md", "structure_check.json", "assets/manifest.json"):
            self.assertTrue((self.output / name).is_file(), name)
        self.assertFalse((self.output / "speaker_notes.md").exists())
        qa = json.loads((self.output / "qa_report.json").read_text(encoding="utf-8"))
        self.assertNotEqual(qa["status"], "pass")
        self.assertEqual(qa["semantic_content_review"], "required")

    def test_source_change_is_detected(self):
        prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)
        write_json(self.output / ".work/slide_plan.json", fixture_plan())
        self.paper.write_bytes(self.paper.read_bytes() + b"changed")
        with self.assertRaises(ValueError):
            finalize(self.output, progress=lambda _: None)

    def test_bad_plan_produces_no_presentation(self):
        prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)
        plan = fixture_plan()
        plan["slides"][2]["numbers"][0]["value"] = .99
        write_json(self.output / ".work/slide_plan.json", plan)
        with self.assertRaises(ValueError):
            finalize(self.output, progress=lambda _: None)
        self.assertFalse((self.output / "presentation.pptx").exists())

    def test_native_table_and_chart(self):
        plan = fixture_plan()
        plan["slides"][1].update(layout="table", table={"headers": ["Model", "Score"], "rows": [["A", ".7"], ["B", ".8"]]})
        plan["slides"][2].update(layout="bar", chart={"categories": ["A", "B"], "series": [{"name": "Score", "values": [.7, .8]}]})
        self.output.mkdir()
        target = render_deck(plan, self.output)
        deck = Presentation(target)
        self.assertTrue(any(s.has_table for s in deck.slides[1].shapes))
        self.assertTrue(any(s.has_chart for s in deck.slides[2].shapes))
        with __import__("zipfile").ZipFile(target) as archive:
            self.assertTrue(any("embeddings" in name for name in archive.namelist()))

    def test_separate_notes_are_opt_in(self):
        self.output.mkdir()
        render_deck(fixture_plan(), self.output, separate_notes=True)
        self.assertTrue((self.output / "speaker_notes.md").is_file())

    def test_synthetic_model_pipeline(self):
        class FakeClient:
            model = "synthetic-fixture-model"
            calls = 0
            def json(self, system, payload, **kwargs):
                self.calls += 1
                if "chunk" in system:
                    return {"paper_type": "method", "evidence": [{**evidence()[0], "claim": "The method combines image and text", "relevance": {"core": 5}}]}
                return fixture_plan()
        client = FakeClient()
        with patch("paper2ppt_app.pipeline.render_previews", return_value={"status": "unavailable"}):
            target = generate(str(self.paper), self.output, SharingConfig(), client, progress=lambda _: None)
        self.assertTrue(target.is_file())
        self.assertEqual(client.calls, 2)
        text = (self.output / "run_config.yaml").read_text(encoding="utf-8")
        self.assertNotIn(str(self.paper), text)
        self.assertIn("synthetic-fixture-model", text)

    def test_same_artifact_is_not_called_an_independent_experiment(self):
        prepare(str(self.paper), self.output, SharingConfig(), progress=lambda _: None)
        write_json(self.output / ".work/slide_plan.json", fixture_plan())
        with patch("paper2ppt_app.pipeline.render_previews", return_value={"status": "unavailable"}):
            finalize(self.output, progress=lambda _: None)
        result = compare(self.output, self.output)
        self.assertIsNone(result["winner"])
        self.assertTrue(result["provenance_concerns"])
        self.assertEqual(result["independence"], "not_proven_by_artifact_checks")


if __name__ == "__main__":
    unittest.main()
