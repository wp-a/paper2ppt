"""Validate the actual renderable plan, including displayed numeric data."""
from __future__ import annotations

import math
import re

from evidence_audit import audit_plan, _decimal_value, _number_tokens, _expected_number_unit
from narrative_audit import check_slide
from .config import SharingConfig

LAYOUTS = {"text", "metrics", "flow", "table", "bar", "figure"}
KINDS = {"cover", "context", "method", "result", "limitation", "summary", "discussion", "resources", "appendix"}


def _schema_errors(plan) -> list[str]:
    if not isinstance(plan, dict):
        return ["页面计划必须是 JSON 对象"]
    slides = plan.get("slides")
    if not isinstance(slides, list) or not slides or not all(isinstance(s, dict) for s in slides):
        return ["slides 必须是非空对象数组"]
    errors = []
    for index, slide in enumerate(slides, 1):
        def error(field):
            errors.append(f"第 {index} 页 {field} 字段格式无效")
        for field in ("title", "kind", "layout", "role", "claim", "source", "limit", "speaker_notes", "evidence_shown"):
            if field in slide and not isinstance(slide[field], str):
                error(field)
        for field in ("bullets", "flow", "evidence_ids"):
            if field in slide and (not isinstance(slide[field], list) or any(not isinstance(s, str) for s in slide[field])):
                error(field)
        for field in ("evidence", "numbers", "metrics", "links"):
            values = slide.get(field, [])
            if not isinstance(values, list) or any(not isinstance(v, dict) for v in values):
                error(field)
        for ev in slide.get("evidence", []) if isinstance(slide.get("evidence", []), list) else []:
            if isinstance(ev, dict) and (not isinstance(ev.get("excerpt"), str) or not isinstance(ev.get("source_location"), dict) or type(ev.get("source_location", {}).get("page")) is not int):
                error("evidence.excerpt/source_location.page")
        for field in ("table", "chart", "figure"):
            if field in slide and not isinstance(slide[field], dict):
                error(field)
        table = slide.get("table")
        if isinstance(table, dict):
            headers, rows = table.get("headers"), table.get("rows")
            if not isinstance(headers, list) or not isinstance(rows, list) or any(not isinstance(row, list) for row in rows):
                error("table.headers/rows")
        chart = slide.get("chart")
        if isinstance(chart, dict):
            categories, series = chart.get("categories"), chart.get("series")
            if not isinstance(categories, list) or not isinstance(series, list) or any(not isinstance(s, dict) or not isinstance(s.get("values"), list) for s in series):
                error("chart.categories/series")
        for metric in slide.get("metrics", []) if isinstance(slide.get("metrics", []), list) else []:
            if isinstance(metric, dict) and (not isinstance(metric.get("label"), str) or not isinstance(metric.get("value"), (str, int, float)) or not isinstance(metric.get("unit", ""), str)):
                error("metrics.label/value/unit")
        for link in slide.get("links", []) if isinstance(slide.get("links", []), list) else []:
            if isinstance(link, dict) and (not isinstance(link.get("label"), str) or not isinstance(link.get("url"), str)):
                error("links.label/url")
    decisions = plan.get("selection")
    if not isinstance(decisions, list) or any(not isinstance(d, dict) or not isinstance(d.get("evidence_id"), str) for d in decisions):
        errors.append("selection 必须包含对象和字符串 evidence_id")
    return errors


def _display_width(text) -> float:
    return sum(1 if ord(char) > 255 else .5 for char in str(text))


def validate_plan(plan: dict, source: dict, config: SharingConfig) -> dict:
    errors, warnings = [], []
    schema_errors = _schema_errors(plan)
    if schema_errors:
        return {"ok": False, "errors": schema_errors, "warnings": [], "semantic_review_required": True}
    slides = plan.get("slides")
    if not isinstance(slides, list) or not slides or not all(isinstance(s, dict) for s in slides):
        return {"ok": False, "errors": ["slides 必须是非空对象数组"], "warnings": []}
    if len(slides) > config.slide_cap:
        errors.append(f"页数 {len(slides)} 超过总上限 {config.slide_cap}")
    if slides[0].get("kind") != "cover":
        errors.append("第一张必须为封面")
    summaries = [i for i, s in enumerate(slides) if s.get("kind") == "summary"]
    if len(summaries) != 1:
        errors.append("需要一张总结页")
    elif len(slides[summaries[0]].get("bullets", [])) != 3:
        errors.append("总结页需要三条有依据的 takeaway")
    discussion = [i for i, s in enumerate(slides) if s.get("kind") == "discussion"]
    if len(discussion) != int(config.discussion != "none"):
        errors.append("开放环节页数与用户设置不一致")
    for i in discussion:
        if slides[i].get("discussion_mode") != config.discussion:
            errors.append("开放环节类型与用户设置不一致")
    resources = [i for i, s in enumerate(slides) if s.get("kind") == "resources"]
    if len(resources) != int(config.resource_links):
        errors.append("资源页与用户设置不一致")
    appendix = [i for i, s in enumerate(slides) if s.get("kind") == "appendix"]
    if bool(appendix) != config.appendix:
        errors.append("附录与用户设置不一致")
    ending = summaries + discussion + resources + appendix
    if ending != sorted(ending) or (appendix and appendix != list(range(appendix[0], len(slides)))):
        errors.append("结尾应按总结、开放环节、资源、附录顺序排列")
    if summaries and any(slides[i].get("kind") not in {"summary", "discussion", "resources", "appendix"} for i in range(summaries[0], len(slides))):
        errors.append("总结后不能再插入新的正文证据页")
    audit = audit_plan(plan, source)
    errors.extend(audit["errors"])
    page_map = {p["page"]: p for p in source["pages"]}
    allowed_links = set()
    for page in source["pages"]:
        allowed_links.update(page.get("links", []))
        allowed_links.update(re.findall(r"https?://[^\s<>]+", page["text"]))
    seconds = 0
    used_ids = set()
    for index, slide in enumerate(slides, 1):
        prefix = f"第 {index} 页"
        if slide.get("kind") not in KINDS or slide.get("layout") not in LAYOUTS:
            errors.append(f"{prefix} 类型或版式无效")
        title = slide.get("title", "")
        if not isinstance(title, str) or not title.strip() or len(title) > 100:
            errors.append(f"{prefix} 标题为空或过长")
        bullets = slide.get("bullets", [])
        if not isinstance(bullets, list) or len(bullets) > 4 or any(not isinstance(b, str) or len(b) > 150 for b in bullets):
            errors.append(f"{prefix} 正文需为最多四条短句")
        notes = slide.get("speaker_notes", "")
        if not isinstance(notes, str) or not notes.strip():
            errors.append(f"{prefix} 缺少讲稿")
        if slide.get("kind") != "appendix":
            zh = len(re.findall(r"[\u4e00-\u9fff]", str(notes)))
            en = len(re.findall(r"[a-zA-Z]+", str(notes)))
            seconds += zh / 240 * 60 + en / 130 * 60
        if slide.get("kind") not in {"cover", "discussion", "resources"} and not slide.get("claim"):
            errors.append(f"{prefix} 缺少中心结论")
        narrative_errors, narrative_warnings = check_slide(index, slide)
        errors.extend(narrative_errors)
        warnings.extend(narrative_warnings)
        known = {(_decimal_value(n.get("value")), _expected_number_unit(n)) for n in slide.get("numbers", [])}
        for number in slide.get("numbers", []):
            if not number.get("metric") or not number.get("population") or not (number.get("unit") or number.get("score_range")):
                errors.append(f"{prefix} 数字记录需包含指标、评价对象及单位或分数范围")
        visible = [title, *bullets, notes, slide.get("claim", ""), slide.get("limit", "")]
        layout = slide.get("layout")
        if _display_width(title) > (90 if slide.get("kind") == "cover" else 58):
            errors.append(f"{prefix} 标题超出当前版式的建议容量，请缩短")
        if layout == "text" and any(_display_width(b) > 62 for b in bullets):
            errors.append(f"{prefix} 单条正文过长，请将细节移入备注")
        if layout in {"metrics", "flow", "table", "bar"} and sum(_display_width(b) for b in bullets) > 75:
            errors.append(f"{prefix} 图表旁的解读过长，请压缩为短句")
        if layout == "metrics":
            metrics = slide.get("metrics", [])
            if not 1 <= len(metrics) <= 4:
                errors.append(f"{prefix} 数字卡应为一到四项")
            for metric in metrics:
                visible.extend([metric["label"], f"{metric['value']} {metric.get('unit', '')}"])
                if _display_width(metric["label"]) > 22 or _display_width(metric["value"]) > 12:
                    errors.append(f"{prefix} 数字卡标签或数值过长")
        elif layout == "flow":
            flow = slide.get("flow", [])
            if not 2 <= len(flow) <= 5 or any(not isinstance(t, str) or len(t) > 70 for t in flow):
                errors.append(f"{prefix} 流程应为二到五个简短步骤")
            visible.extend(flow)
        elif layout == "table":
            table = slide.get("table", {})
            headers, rows = table.get("headers", []), table.get("rows", [])
            if not 1 <= len(headers) <= 6 or not 1 <= len(rows) <= 6 or any(len(row) != len(headers) for row in rows):
                errors.append(f"{prefix} 表格超出六列六行或列数不一致")
            visible.extend(str(v) for row in [headers, *rows] for v in row)
            if any(_display_width(v) > max(8, 54 / max(1, len(headers))) for row in [headers, *rows] for v in row):
                errors.append(f"{prefix} 表格单元格文字过长，请精简或移入附录")
        elif layout == "bar":
            chart = slide.get("chart", {})
            categories, series = chart.get("categories", []), chart.get("series", [])
            if not 1 <= len(categories) <= 8 or not 1 <= len(series) <= 3:
                errors.append(f"{prefix} 图表超出八类三组数据的限制")
            visible.extend(map(str, categories))
            for item in series:
                values = item.get("values", [])
                if len(values) != len(categories) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
                    errors.append(f"{prefix} 图表数据缺失或无效")
                visible.extend(f"{v} {chart.get('unit', '')}" for v in values)
                visible.append(str(item.get("name", "")))
        elif layout == "figure":
            figure = slide.get("figure", {})
            doc, page = figure.get("document", "paper"), figure.get("page")
            if not any(p["document"] == doc and p["document_page"] == page for p in source["pages"]):
                errors.append(f"{prefix} 图片页码不存在")
            locations = [page_map.get(e.get("source_location", {}).get("page"), {}) for e in slide.get("evidence", [])]
            if not any(p.get("document") == doc and p.get("document_page") == page for p in locations):
                errors.append(f"{prefix} 图片与引用证据页不一致，请补充图注或同页证据")
            crop = figure.get("crop", [0, 0, 1, 1])
            if not isinstance(crop, list) or len(crop) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in crop) or not (0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1):
                errors.append(f"{prefix} 图片裁剪范围无效")
            warnings.append(f"{prefix} 原图标签、坐标和裁剪完整性需视觉复核")
        for text in visible:
            for value, unit in _number_tokens(str(text)):
                if (value, unit) not in known:
                    errors.append(f"{prefix} 展示或讲稿数字 {value} 没有数值及单位一致的 numbers 证据记录")
        for link in slide.get("links", []):
            url = link.get("url", "")
            if url not in allowed_links or not url.startswith(("https://", "http://")):
                errors.append(f"{prefix} 资源链接未在论文中找到")
        used_ids.update(slide.get("evidence_ids", []))
    if seconds < config.duration_minutes * 60 * .6:
        warnings.append(f"讲稿按中文每分钟 240 字、英文 130 词估算约 {seconds / 60:.1f} 分钟，短于目标时长，演讲者需补充讲解或调整目标")
    elif seconds > config.duration_minutes * 60 * 1.25:
        warnings.append(f"讲稿估算约 {seconds / 60:.1f} 分钟，可能超时，请精简或增加时长")
    decisions = plan.get("selection", [])
    if not isinstance(decisions, list) or any(not isinstance(d, dict) or not d.get("reason") or d.get("decision") not in {"keep", "omit", "appendix"} for d in decisions):
        errors.append("内容取舍表必须记录每项保留、舍弃或附录的理由")
    else:
        by_id = {d.get("evidence_id"): d for d in decisions}
        if len(by_id) != len(decisions):
            errors.append("内容取舍表的 evidence_id 不能重复")
        for evidence_id in used_ids:
            if evidence_id not in by_id or by_id[evidence_id]["decision"] == "omit":
                errors.append(f"使用了未保留的证据 {evidence_id}")
        for slide in slides:
            if slide.get("kind") != "appendix":
                for evidence_id in slide.get("evidence_ids", []):
                    if by_id.get(evidence_id, {}).get("decision") == "appendix":
                        errors.append(f"附录证据 {evidence_id} 被用于正文")
    return {"ok": not errors, "errors": list(dict.fromkeys(errors)), "warnings": list(dict.fromkeys(warnings)), "estimated_notes_minutes": round(seconds / 60, 1), "evidence_audit": audit, "semantic_review_required": True}
