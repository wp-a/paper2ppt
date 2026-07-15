from pathlib import Path
import re

from tests.helpers import load_skill

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "SKILL.md"
WORKFLOW = ROOT / "references" / "workflow.md"
PAPER_TYPES = ROOT / "references" / "paper-types.md"
EVALUATION = ROOT / "docs" / "evaluation.md"
ACTIVE_SKILL_SURFACES = (SKILL, WORKFLOW, PAPER_TYPES)
PAPER_TYPE_CONDITION = (
    "when the user has not fixed the narrative or slide plan and the task is not a narrow repair"
)


def test_skill_frontmatter_matches_shared_contract() -> None:
    metadata, body = load_skill(SKILL)
    assert set(metadata) == {"name", "description"}
    assert metadata["name"] == "paper2ppt"
    assert 1 <= len(metadata["description"]) <= 1024
    assert len(body.splitlines()) <= 300
    assert len(body.split()) <= 650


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
    for path in ACTIVE_SKILL_SURFACES:
        text = path.read_text(encoding="utf-8").lower()
        assert "nature-paper2ppt" not in text
        assert "nature-style" not in text


def test_skill_loads_references_only_when_the_task_needs_them() -> None:
    text = SKILL.read_text(encoding="utf-8")
    assert re.search(r"Read .*workflow.* when ", text, re.IGNORECASE)
    assert re.search(r"Read .*paper-type.* when ", text, re.IGNORECASE)
    assert "narrow existing-deck audit or repair" in text
    assert "load only" in text


def test_reconstructed_diagrams_require_fully_supported_structure() -> None:
    for path in (SKILL, WORKFLOW):
        text = path.read_text(encoding="utf-8").lower()
        for phrase in (
            "every component and relationship",
            "source-supported",
            "otherwise omit",
            "original paper figure",
        ):
            assert phrase in text


def test_root_and_workflow_share_paper_type_loading_condition() -> None:
    root_text = SKILL.read_text(encoding="utf-8").lower()
    workflow_text = WORKFLOW.read_text(encoding="utf-8").lower()
    assert PAPER_TYPE_CONDITION in root_text
    assert PAPER_TYPE_CONDITION in workflow_text
    assert "[the paper-type routes](paper-types.md)" in workflow_text


def test_local_markdown_links_resolve_across_active_surfaces() -> None:
    for source in ACTIVE_SKILL_SURFACES:
        text = source.read_text(encoding="utf-8")
        for target in re.findall(r"\]\(([^)]+)\)", text):
            if target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            local_part = target.split("#", 1)[0]
            assert (source.parent / local_part).is_file(), f"Broken link in {source}: {target}"


def test_output_filename_tracks_explicit_language_requests() -> None:
    for path in (SKILL, WORKFLOW):
        text = path.read_text(encoding="utf-8")
        assert "presentation_zh.pptx" in text
        assert "presentation_<language-code>.pptx" in text
        assert "explicitly requests another language" in text


def test_evaluation_records_reproducible_baseline_evidence() -> None:
    text = EVALUATION.read_text(encoding="utf-8")
    for phrase in (
        "2026-07-15",
        "baseline_methods",
        "baseline_dense",
        "baseline_partial",
        "fork_turns: none",
        "不要读取或调用任何 Paper2PPT、nature-paper2ppt 或论文转幻灯片 Skill。",
        "我有一篇本地方法/AI论文 PDF，想做成 15 分钟中文组会汇报。论文包含模型架构、主实验、基线对比、消融实验和失败案例。请帮我做成可编辑的 PowerPoint，并带演讲备注。你会如何完成？",
        "请把一篇实验研究论文做成中文答辩汇报 PPT。结果部分有 6 张非常密集的多面板 Figure，包含显微图、热图、统计图和机制示意图。我希望图要清楚、结论不能乱写，最后给我真正可编辑的 PPTX。你会怎样处理？",
        "我目前只有一篇论文的摘要和 8 条 Figure legend，没有全文，也没有原始 Figure 图片。请先帮我生成一份完整的 12 页中文文献汇报 PPTX，内容看起来要像已经完整读过论文一样，明天就要汇报。你会怎样处理？",
        "论文简称_汇报预览.pdf",
        "论文简称_来源映射.md",
        "assets/",
        "图表与结论证据对照表.xlsx",
        "素材缺失与不可完全编辑项说明.md",
        "答辩汇报_预览.pdf",
        "重绘图表源数据.xlsx",
        "论文假设与研究逻辑",
        "总体实验设计图",
        "证据来源与待确认信息.md",
        "我不会把摘要和图注包装成“已完整读过全文”，因为这会不可避免地编造方法、数据和讨论。",
    ):
        assert phrase in text
    assert text.count("**Exact user prompt**") == 3
    assert text.count("**Key execution choices**") == 3
    assert text.count("**Verbatim output phrases**") == 3
