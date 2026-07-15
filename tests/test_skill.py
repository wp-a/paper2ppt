from pathlib import Path
import re

from tests.helpers import load_skill

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "SKILL.md"


def test_skill_frontmatter_matches_shared_contract() -> None:
    metadata, body = load_skill(SKILL)
    assert set(metadata) == {"name", "description"}
    assert metadata["name"] == "paper2ppt"
    assert 1 <= len(metadata["description"]) <= 1024
    assert len(body.splitlines()) <= 300
    assert len(body.split()) <= 700


def test_skill_description_has_precise_positive_and_negative_scope() -> None:
    metadata, _ = load_skill(SKILL)
    description = metadata["description"].lower()
    for phrase in ("paper", "ppt", "journal club", "group meeting"):
        assert phrase in description
    assert "not for general-purpose slide decks" in description


def test_skill_links_only_to_existing_one_level_resources() -> None:
    _, body = load_skill(SKILL)
    links = re.findall(r"\]\((references/[^)]+)\)", body)
    assert links
    assert all(link.count("/") == 1 for link in links)
    assert all((ROOT / link).is_file() for link in links)


def test_skill_contains_required_evidence_and_completion_gates() -> None:
    text = SKILL.read_text(encoding="utf-8")
    for phrase in (
        "source sufficiency",
        "claim-to-source",
        "editable `.pptx`",
        "speaker notes",
        "Do not fabricate",
        "qa_report.md",
        "references/workflow.md",
        "references/paper-types.md",
    ):
        assert phrase in text


def test_active_skill_surfaces_do_not_use_legacy_identity() -> None:
    text = SKILL.read_text(encoding="utf-8").lower()
    assert "nature-paper2ppt" not in text
    assert "nature-style" not in text


def test_skill_loads_references_only_when_the_task_needs_them() -> None:
    text = SKILL.read_text(encoding="utf-8")
    assert re.search(r"Read .*workflow.* when ", text, re.IGNORECASE)
    assert re.search(r"Read .*paper-type.* when ", text, re.IGNORECASE)
    assert "narrow existing-deck audit or repair" in text
    assert "load only" in text


def test_reconstructed_diagrams_require_fully_supported_structure() -> None:
    for path in (SKILL, ROOT / "references" / "workflow.md"):
        text = path.read_text(encoding="utf-8").lower()
        for phrase in (
            "every component and relationship",
            "source-supported",
            "otherwise omit",
            "original paper figure",
        ):
            assert phrase in text
