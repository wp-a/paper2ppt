import json
from pathlib import Path
import subprocess
import sys
import zipfile

from PIL import Image
from pptx import Presentation
from pptx.util import Inches


ROOT = Path(__file__).resolve().parents[1]
INSPECTOR = ROOT / "scripts" / "inspect_pptx.py"
QUALITY_GATES = ROOT / "references" / "quality-gates.md"


def run_inspector(
    deck: Path,
    *extra: str,
    cwd: Path = ROOT,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(INSPECTOR), str(deck), "--json", *extra],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def result_json(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.stderr == ""
    return json.loads(result.stdout)


def add_meaningful_notes(slide, text: str = "Evidence, limitation, and transition.") -> None:
    slide.notes_slide.notes_text_frame.text = text


def make_deck(
    path: Path,
    *,
    slides: int = 1,
    notes: bool = True,
    image: Path | None = None,
) -> Presentation:
    presentation = Presentation()
    for index in range(slides):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_textbox(
            Inches(0.75), Inches(0.75), Inches(3), Inches(0.75)
        ).text = f"Slide {index + 1}"
        if notes:
            add_meaningful_notes(slide, f"Evidence for slide {index + 1}.")
        if image is not None and index == 0:
            slide.shapes.add_picture(
                str(image), Inches(1), Inches(2), width=Inches(1)
            )
    presentation.save(path)
    return presentation


def test_valid_pptx_reports_slides_media_notes_and_bounds(tmp_path: Path) -> None:
    image = tmp_path / "figure.png"
    Image.new("RGB", (32, 24), "white").save(image)
    deck = tmp_path / "deck.pptx"
    make_deck(deck, slides=2, image=image)

    result = run_inspector(deck, "--require-notes")

    assert result.returncode == 0
    payload = result_json(result)
    assert list(payload) == [
        "ok",
        "file",
        "slides",
        "media",
        "notes_slides",
        "out_of_bounds",
        "warnings",
        "errors",
    ]
    assert payload == {
        "ok": True,
        "file": str(deck.resolve()),
        "slides": 2,
        "media": 1,
        "notes_slides": 2,
        "out_of_bounds": [],
        "warnings": [],
        "errors": [],
    }


def test_shape_outside_slide_is_reported_actionably(tmp_path: Path) -> None:
    deck = tmp_path / "outside.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(
        -int(presentation.slide_width * 0.02),
        Inches(1),
        Inches(1),
        Inches(0.5),
    )
    shape.name = "Outside evidence label"
    shape.text = "Source"
    add_meaningful_notes(slide)
    presentation.save(deck)

    result = run_inspector(deck)

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["ok"] is False
    assert len(payload["out_of_bounds"]) == 1
    finding = payload["out_of_bounds"][0]
    assert finding["slide"] == 1
    assert finding["shape"] == "Outside evidence label"
    assert finding["severity"] == "error"
    assert finding["sides"] == ["left"]
    assert finding["overflow_percent"]["left"] > 1
    assert "move or resize" in finding["action"].lower()
    assert any(
        "Slide 1" in error and "Outside evidence label" in error
        for error in payload["errors"]
    )


def test_one_percent_or_smaller_bleed_is_not_a_hard_failure(tmp_path: Path) -> None:
    deck = tmp_path / "bleed.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(
        -int(presentation.slide_width * 0.01),
        Inches(1),
        Inches(1),
        Inches(0.5),
    )
    shape.name = "Intentional bleed"
    shape.text = "Edge"
    add_meaningful_notes(slide)
    presentation.save(deck)

    result = run_inspector(deck)

    assert result.returncode == 0
    payload = result_json(result)
    assert payload["ok"] is True
    assert payload["out_of_bounds"][0]["severity"] == "warning"
    assert payload["out_of_bounds"][0]["sides"] == ["left"]
    assert any("bleed" in warning.lower() for warning in payload["warnings"])
    assert payload["errors"] == []


def test_more_than_one_percent_bleed_is_a_hard_failure(tmp_path: Path) -> None:
    deck = tmp_path / "material-bleed.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(
        Inches(1),
        Inches(1),
        presentation.slide_width,
        Inches(0.5),
    )
    shape.name = "Wide background"
    shape.text = "Background"
    add_meaningful_notes(slide)
    presentation.save(deck)

    payload = result_json(run_inspector(deck))

    assert payload["ok"] is False
    finding = payload["out_of_bounds"][0]
    assert finding["severity"] == "error"
    assert finding["sides"] == ["right"]
    assert finding["overflow_percent"]["right"] > 1


def test_one_emu_above_the_bleed_limit_is_a_hard_failure(tmp_path: Path) -> None:
    deck = tmp_path / "just-over-limit.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(
        -int(presentation.slide_width * 0.01) - 1,
        Inches(1),
        Inches(1),
        Inches(0.5),
    )
    shape.name = "Barely outside"
    add_meaningful_notes(slide)
    presentation.save(deck)

    result = run_inspector(deck)

    assert result.returncode == 1
    finding = result_json(result)["out_of_bounds"][0]
    assert finding["severity"] == "error"
    assert finding["overflow_percent"]["left"] > 1


def test_missing_notes_warn_by_default_and_error_when_required(tmp_path: Path) -> None:
    deck = tmp_path / "missing-notes.pptx"
    make_deck(deck, slides=2, notes=False)

    optional = run_inspector(deck)
    required = run_inspector(deck, "--require-notes")

    assert optional.returncode == 0
    optional_payload = result_json(optional)
    assert optional_payload["notes_slides"] == 0
    assert any("slides 1, 2" in warning.lower() for warning in optional_payload["warnings"])
    assert optional_payload["errors"] == []

    assert required.returncode == 1
    required_payload = result_json(required)
    assert any("slides 1, 2" in error.lower() for error in required_payload["errors"])


def test_empty_or_whitespace_only_notes_are_not_meaningful(tmp_path: Path) -> None:
    deck = tmp_path / "empty-notes.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide.notes_slide.notes_text_frame.text = "  \n\t"
    presentation.save(deck)

    result = run_inspector(deck, "--require-notes")

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["notes_slides"] == 1
    assert any("slide 1" in error.lower() for error in payload["errors"])


def test_invalid_zip_returns_package_error(tmp_path: Path) -> None:
    deck = tmp_path / "not-a-package.pptx"
    deck.write_text("not a zip package", encoding="utf-8")

    result = run_inspector(deck)

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["slides"] == 0
    assert any("ZIP" in error for error in payload["errors"])


def test_unreadable_presentation_inside_zip_returns_reopen_error(tmp_path: Path) -> None:
    deck = tmp_path / "corrupt.pptx"
    with zipfile.ZipFile(deck, "w") as package:
        package.writestr("[Content_Types].xml", "<Types/>")

    result = run_inspector(deck)

    assert result.returncode == 1
    payload = result_json(result)
    assert any("reopen" in error.lower() for error in payload["errors"])


def test_missing_input_is_a_clean_qa_error(tmp_path: Path) -> None:
    deck = tmp_path / "missing.pptx"

    result = run_inspector(deck)

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["file"] == str(deck.resolve())
    assert any("does not exist" in error.lower() for error in payload["errors"])


def test_markdown_report_contains_actionable_findings(tmp_path: Path) -> None:
    deck = tmp_path / "report-deck.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(
        -int(presentation.slide_width * 0.02),
        Inches(1),
        Inches(1),
        Inches(0.5),
    )
    shape.name = "Escaping source"
    shape.text = "Source"
    presentation.save(deck)
    report = tmp_path / "qa_report.md"

    first = run_inspector(deck, "--report", str(report))
    first_text = report.read_text(encoding="utf-8")
    second = run_inspector(deck, "--report", str(report))

    assert first.returncode == second.returncode == 1
    assert first_text == report.read_text(encoding="utf-8")
    assert "# Paper2PPT structural QA report" in first_text
    assert "Status: fail" in first_text
    assert "Slides: 1" in first_text
    assert "Slide dimensions:" in first_text
    assert "Slide 1" in first_text
    assert "Escaping source" in first_text
    assert "Move or resize" in first_text
    assert "structural checks only" in first_text


def test_report_parent_is_not_created_and_write_failure_is_reported(
    tmp_path: Path,
) -> None:
    deck = tmp_path / "deck.pptx"
    make_deck(deck)
    report = tmp_path / "missing-parent" / "qa_report.md"

    result = run_inspector(deck, "--report", str(report))

    assert result.returncode == 1
    assert not report.parent.exists()
    payload = result_json(result)
    assert payload["ok"] is False
    assert any("report" in error.lower() and "parent" in error.lower() for error in payload["errors"])


def test_cli_usage_errors_exit_two() -> None:
    result = subprocess.run(
        [sys.executable, str(INSPECTOR)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert "usage:" in result.stderr.lower()


def test_quality_gate_documents_the_structural_inspector_contract() -> None:
    guidance = QUALITY_GATES.read_text(encoding="utf-8")

    assert (
        "python scripts/inspect_pptx.py deck.pptx "
        "[--require-notes] [--json] [--report qa_report.md]"
    ) in guidance
    assert "package-level count" in guidance
    assert "meaningful speaker-note text" in guidance
    assert "does not replace content QA or rendered visual QA" in guidance
