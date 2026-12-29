"""Sharing choices and reproducible, secret-free configuration."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math

PAPER_TYPES = ("auto", "benchmark", "method", "dataset", "system", "theory", "survey", "application")
DISCUSSION_HELP = "开放环节是报告结束后的提问、讨论或交流时间，可选择 Q&A、讨论问题或下一步工作，不承担新的论文证据。"


def recommended_slides(minutes: float) -> tuple[int, int]:
    if minutes <= 10:
        return max(3, round(minutes * .7)), max(4, round(minutes * .9))
    if minutes <= 20:
        return round(7 + (minutes - 10) * .3), round(9 + (minutes - 10) * .3)
    return round(10 + (minutes - 20) * .3), round(12 + (minutes - 20) * .4)


@dataclass
class SharingConfig:
    slide_language: str = "zh"
    notes_language: str = "zh"
    audience: str = "跨方向研究生"
    setting: str = "课题组论文分享"
    goal: str = "理解研究问题、核心证据和适用边界"
    duration_minutes: float = 20
    slide_cap: int = 12
    discussion: str = "none"
    resource_links: bool = False
    appendix: bool = False
    paper_type: str = "auto"
    reference_mode: str = "both"
    separate_notes: bool = False

    def validate(self) -> list[str]:
        if self.slide_language not in {"zh", "en"} or self.notes_language not in {"zh", "en"}:
            raise ValueError("页面和讲稿语言请选择 zh 或 en")
        if isinstance(self.duration_minutes, bool) or not isinstance(self.duration_minutes, (int, float)) or not math.isfinite(self.duration_minutes) or not 1 <= self.duration_minutes <= 180:
            raise ValueError("时长应在 1 到 180 分钟之间")
        if isinstance(self.slide_cap, bool) or not isinstance(self.slide_cap, int) or not 4 <= self.slide_cap <= 80:
            raise ValueError("总页数上限应为 4 到 80 的整数，包含封面、结尾和附录")
        if self.paper_type not in PAPER_TYPES:
            raise ValueError("未知论文类型")
        if self.discussion not in {"none", "qa", "questions", "next_steps"}:
            raise ValueError("未知开放环节选项")
        if self.reference_mode not in {"none", "visual", "narrative", "both"}:
            raise ValueError("未知参考方式")
        for name in ("resource_links", "appendix", "separate_notes"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} 应为布尔值")
        for name in ("audience", "setting", "goal"):
            if not isinstance(getattr(self, name), str) or not getattr(self, name).strip():
                raise ValueError(f"请填写 {name}")
        minimum = 4 + int(self.discussion != "none") + int(self.resource_links) + int(self.appendix)
        if self.slide_cap < minimum:
            raise ValueError(f"当前结尾设置至少需要 {minimum} 页，请提高上限或减少选项")
        low, high = recommended_slides(self.duration_minutes)
        messages = []
        if high > self.slide_cap:
            messages.append(f"{self.duration_minutes:g} 分钟建议 {low}–{high} 页，当前上限 {self.slide_cap} 页。可提高上限，或减少内容。工具不会自动突破上限。")
        return messages

    def to_dict(self) -> dict:
        self.validate()
        return asdict(self)
