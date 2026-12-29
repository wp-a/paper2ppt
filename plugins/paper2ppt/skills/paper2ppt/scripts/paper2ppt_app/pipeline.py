"""A reproducible pipeline shared by the desktop UI, CLI and agent Skill."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

import yaml

from evidence_audit import normalize_text
from inspect_pptx import inspect_pptx
from .config import SharingConfig
from .planning import DOSSIER_PROMPT, PLAN_PROMPT, ROUTES, chunks, rank_evidence
from .rendering import render_deck, render_previews
from .sources import extract_assets, extract_documents, inspect_reference, resolve_pdf, write_json
from .validation import validate_plan


def runtime_provenance() -> dict:
    root = Path(__file__).resolve().parents[2]
    skill = root / "SKILL.md"
    if not skill.is_file():
        skill = root.parent / "SKILL.md"
    try:
        commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        commit = ""
    digest = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return {"skill_sha256": hashlib.sha256(skill.read_bytes()).hexdigest() if skill.is_file() else None, "application_sha256": digest.hexdigest(), "git_commit": commit or None, "python": platform.python_version(), "execution": "fresh-source-index-and-plan"}


def prepare(source: str, output: Path, config: SharingConfig, *, supplements: list[str] | None = None, reference: str | None = None, progress=print) -> dict:
    config_warnings = config.validate()
    output = output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("请选择新的空输出目录。每次生成使用独立目录，避免旧计划或旧 PPT 混入")
    output.mkdir(parents=True, exist_ok=True)
    working = output / ".work"
    working.mkdir()
    progress("读取论文和补充材料")
    paths = [resolve_pdf(source, working / "paper.pdf")]
    for n, supplement in enumerate(supplements or [], 1):
        paths.append(resolve_pdf(supplement, working / f"supplement-{n}.pdf"))
    index = extract_documents(paths, working)
    document_paths = {doc["id"]: str(path) for doc, path in zip(index["documents"], paths)}
    write_json(working / "local_sources.json", document_paths)
    ref = inspect_reference(Path(reference), working / "reference") if reference and config.reference_mode != "none" else None
    if ref:
        write_json(working / "reference.json", ref)
    run = {"schema_version": 1, "source": index["source"], "supplements": index["documents"][1:], "sharing": config.to_dict(), "reference": {"supplied": bool(ref), "mode": config.reference_mode if ref else "none", "sha256": ref["sha256"] if ref else None}, "speaker_notes": "embedded_in_pptx", "provenance": runtime_provenance(), "warnings": config_warnings}
    (output / "run_config.yaml").write_text(yaml.safe_dump(run, allow_unicode=True, sort_keys=False), encoding="utf-8")
    request = {"instructions": PLAN_PROMPT, "sharing": config.to_dict(), "routes": ROUTES, "source_index": index, "reference_structure": {"pages": ref["pages"], "note": ref.get("note")} if ref and config.reference_mode in {"narrative", "both"} else None, "reference_images": [str(Path(p).relative_to(output)) for p in ref.get("images", [])] if ref and config.reference_mode in {"visual", "both"} else [], "output_contract": "First extract exact source evidence into .work/claim_index.json as {evidence:[{id,excerpt,source_location,...}]}. Cover every id exactly once in selection. Write final plan JSON to .work/slide_plan.json. Do not use earlier plans or presentations. Then run run_app.py finalize OUTPUT."}
    write_json(working / "generation_request.json", request)
    progress("已创建独立任务，原文索引和生成请求已保存")
    return {"index": index, "reference": ref, "request": request, "config": run}


def _check_dossier(dossier: dict, index: dict) -> list[str]:
    pages = {p["page"]: normalize_text(p["text"]) for p in index["pages"]}
    errors = []
    evidence = dossier.get("evidence")
    if not isinstance(evidence, list):
        return ["evidence must be an array"]
    for n, item in enumerate(evidence, 1):
        if not isinstance(item, dict):
            errors.append(f"evidence {n} must be an object")
            continue
        excerpt = item.get("excerpt", "")
        location = item.get("source_location", {})
        page = location.get("page") if isinstance(location, dict) else None
        if type(page) is not int or not isinstance(excerpt, str) or not excerpt.strip() or normalize_text(excerpt) not in pages.get(page, ""):
            errors.append(f"evidence {n}: excerpt absent from cited page")
    return errors


def generate(source: str, output: Path, config: SharingConfig, client, *, supplements=None, reference=None, reference_vision=False, progress=print) -> Path:
    state = prepare(source, output, config, supplements=supplements, reference=reference, progress=progress)
    working = output / ".work"
    evidence, votes = [], []
    for n, chunk in enumerate(chunks(state["index"]), 1):
        progress(f"提取第 {n} 组原文证据")
        payload = {"sharing": config.to_dict(), "pages": chunk}
        dossier = client.json(DOSSIER_PROMPT, payload)
        errors = _check_dossier(dossier, state["index"])
        if errors:
            dossier = client.json(DOSSIER_PROMPT, {**payload, "previous_output": dossier, "fix_errors": errors})
            errors = _check_dossier(dossier, state["index"])
        if errors:
            write_json(working / "dossier_errors.json", {"errors": errors})
            raise ValueError("原文证据摘录核对失败。已停止生成，未用推测内容替代")
        evidence.extend(dossier["evidence"])
        votes.append(dossier.get("paper_type", "method"))
    if not evidence:
        raise ValueError("未提取到可核验的证据，不生成空壳 PPT")
    evidence = rank_evidence(evidence, config)
    for item in evidence:
        page = next(p for p in state["index"]["pages"] if p["page"] == item["source_location"]["page"])
        item["source_location"].update({"document": page["document"], "document_page": page["document_page"]})
    write_json(working / "claim_index.json", {"evidence": evidence})
    paper_type = config.paper_type if config.paper_type != "auto" else max(set(votes), key=votes.count)
    payload = {"sharing": config.to_dict(), "paper_type_suggestion": paper_type, "route": ROUTES.get(paper_type, ROUTES["method"]), "source_metadata": state["index"]["documents"], "evidence": evidence, "source_resources": [url for p in state["index"]["pages"] for url in p.get("links", [])]}
    ref = state["reference"]
    if ref and config.reference_mode in {"narrative", "both"}:
        payload["reference_structure_untrusted"] = ref["pages"]
    images = [Path(path) for path in ref["images"]] if ref and reference_vision and config.reference_mode in {"visual", "both"} else None
    if ref and not images and config.reference_mode in {"visual", "both"}:
        state["config"]["warnings"].append("没有向模型提供参考图片，本轮未学习参考视觉风格。叙事参考是否提供取决于所选参考方式")
    progress("根据听众、目标和时长规划页面，记录内容取舍")
    plan = client.json(PLAN_PROMPT, payload, images=images)
    for attempt in range(3):
        validation = validate_plan(plan, state["index"], config)
        decisions = plan.get("selection", [])
        expected = {e["id"] for e in evidence}
        actual = [d.get("evidence_id") for d in decisions if isinstance(d, dict)]
        if len(actual) != len(set(actual)) or set(actual) != expected:
            validation["errors"].append("selection must cover each supplied evidence_id exactly once")
            validation["ok"] = False
        write_json(working / "slide_plan.json", plan)
        write_json(working / "plan_validation.json", validation)
        if validation["ok"]:
            break
        if attempt == 2:
            raise ValueError("页面计划未通过证据或结构核对，已保存错误清单，未输出看似成功的 PPT")
        progress("修正页面计划中的证据或配置问题")
        plan = client.json(PLAN_PROMPT, {**payload, "previous_plan": plan, "fix_errors": validation["errors"]}, images=images)
    state["config"]["model"] = {"name": client.model, "request_count": client.calls}
    (output / "run_config.yaml").write_text(yaml.safe_dump(state["config"], allow_unicode=True, sort_keys=False), encoding="utf-8")
    return finalize(output, progress=progress)


def finalize(output: Path, *, plan_path: Path | None = None, progress=print) -> Path:
    output = output.resolve()
    working = output / ".work"
    run = yaml.safe_load((output / "run_config.yaml").read_text(encoding="utf-8"))
    config = SharingConfig(**run["sharing"])
    config.validate()
    index = json.loads((working / "source_index.json").read_text(encoding="utf-8"))
    paths = {key: Path(value) for key, value in json.loads((working / "local_sources.json").read_text(encoding="utf-8")).items()}
    for document in index["documents"]:
        if hashlib.sha256(paths[document["id"]].read_bytes()).hexdigest() != document["sha256"]:
            raise ValueError("源文件在本次任务中发生变化，请重新创建任务")
    plan = json.loads((plan_path or working / "slide_plan.json").read_text(encoding="utf-8"))
    validation = validate_plan(plan, index, config)
    claim_path = working / "claim_index.json"
    if claim_path.is_file():
        dossier = json.loads(claim_path.read_text(encoding="utf-8"))
        dossier_errors = _check_dossier(dossier, index)
        validation["errors"].extend(dossier_errors)
        candidates = dossier.get("evidence", [])
        expected = [e.get("id") for e in candidates if isinstance(e, dict)]
        actual = [d.get("evidence_id") for d in plan.get("selection", []) if isinstance(d, dict)] if isinstance(plan, dict) and isinstance(plan.get("selection"), list) else []
        if any(not isinstance(v, str) for v in expected) or len(set(str(v) for v in expected)) != len(expected) or set(map(str, expected)) != set(map(str, actual)):
            validation["errors"].append("内容取舍表必须完整覆盖候选证据索引")
        validation["ok"] = not validation["errors"]
    else:
        validation["warnings"].append("未提供候选证据索引，内容取舍仅核对了计划中声明的证据，未确认舍弃项是否完整")
    write_json(working / "plan_validation.json", validation)
    if not validation["ok"]:
        raise ValueError("计划校验未通过，详见 .work/plan_validation.json，未生成 PPT")
    progress("提取论文原图并生成可编辑的 PowerPoint 和备注")
    assets = extract_assets(plan, paths, output)
    target = render_deck(plan, output, separate_notes=config.separate_notes)
    structure, _ = inspect_pptx(target, require_notes=True)
    write_json(output / "structure_check.json", structure)
    if not structure["ok"]:
        target.rename(output / "presentation.failed.pptx")
        raise ValueError("生成的文件未通过结构检查，已标为 failed，详见 structure_check.json")
    progress("检查讲稿时长、来源和可用的页面预览")
    preview = render_previews(target, output)
    write_json(output / "evidence_map.json", validation["evidence_audit"])
    write_json(output / "content_selection.json", plan.get("selection", []))
    write_json(output / "assets" / "manifest.json", assets)
    (output / "asset_manifest.md").write_text("# 素材来源\n\n" + ("\n".join(f"- {r['asset']}，{r['document']} 第 {r['page']} 页，{r['figure']}，用于幻灯片 {r['slide']}，裁剪范围 {r['crop']}。" for r in assets) or "本次没有提取原图。图表和流程由可编辑 PowerPoint 对象构成。"), encoding="utf-8")
    run["paper_type"] = plan.get("paper_type")
    run["plan_sha256"] = hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    (output / "run_config.yaml").write_text(yaml.safe_dump(run, allow_unicode=True, sort_keys=False), encoding="utf-8")
    warnings = run.get("warnings", []) + validation["warnings"]
    qa = {"status": "automated-checks-passed-review-required", "source_sufficiency": "partial-paper" if index["empty_text_pages"] else "full-paper", "empty_text_pages": index["empty_text_pages"], "literal_evidence_check": "pass", "structural_check": "pass", "semantic_content_review": "required", "visual_check": preview, "estimated_notes_minutes": validation["estimated_notes_minutes"], "warnings": warnings, "presentation_sha256": hashlib.sha256(target.read_bytes()).hexdigest()}
    write_json(output / "qa_report.json", qa)
    lines = ["# 生成与质量检查记录", "", "状态为 automated-checks-passed-review-required。自动检查通过，科学语义和投影可读性仍需审阅。", "", f"来源充分性为 {qa['source_sufficiency']}。没有读取到文字的全局页码为 {index['empty_text_pages']}。", f"实际页数为 {len(plan['slides'])}，总上限为 {config.slide_cap}。", f"讲稿按中文每分钟 240 字、英文每分钟 130 词估算约 {validation['estimated_notes_minutes']} 分钟。", f"备注已嵌入每页 PPT。独立讲稿文件设置为 {config.separate_notes}。", f"预览状态为 {preview['status']}。{preview.get('reason', '')}", "", "摘录和数字匹配通过，不等于结论语义已经证实。需要检查图表是否真正支持页面结论，是否遗漏关键条件和不确定性。", "", "## 提醒", *[f"- {warning}" for warning in warnings]]
    (output / "qa_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    progress("已生成 PPT，自动检查结果和需要复核的项目均已记录")
    return target
