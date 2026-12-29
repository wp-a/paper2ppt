# Changelog

本文件记录 Paper2PPT 的用户可见变化。格式参考 Keep a Changelog，版本遵循 Semantic Versioning。

## [Unreleased] — portable-workflow development branch

### Added

- 新增桌面表单与 Windows 双击入口，支持页面和备注分别设置中英文。
- 新增兼容模型接口与 Agent 交接两条运行路径，保留原有 Skill 和插件。
- 新增七类论文路线、候选证据排序、逐项内容取舍和可选结尾设置。
- 新增本地与开放 PDF、arXiv、DOI 网页和补充材料处理。参考材料独立于原文证据。
- 新增可编辑文本、流程、表格、柱状图与嵌入备注，独立讲稿按需导出。
- 新增原文摘录与数字核对、页数和文字容量约束、时长估算、配置与指纹记录。
- 新增离线流程测试与 A/B 产物核对工具。该工具不自动判断科学质量或宣布胜者。

### Fixed

- 修复 arXiv 标识匹配，以及数字紧贴中文时可能漏检的问题。
- 百分比和百分点分别核对，拦截无穷值与无效计划字段。

### Known limitations

- 开发版本尚无真实模型全文生成的本轮验证。扫描件需先 OCR，PPTX 参考暂只提取文字顺序。
- 实际预览需要 LibreOffice。自动摘录匹配不能替代科学语义审阅和视觉审阅。

## [0.1.0] - 2026-07-15

### Added

- 新增中文优先、英文等价的仓库文档与 Codex / Claude Code / Agent Skills 安装路径。
- 新增 evidence-first 论文转 PPTX 工作流、六类论文叙事路由、适应性幻灯片设计与三层质量门。
- 新增输入预检、PPTX 结构检查和仓库契约校验脚本。
- 新增 Codex 与 Claude Code 插件 manifest、marketplace 目录和 canonical Skill 同步检查。
- 新增基于 CC BY 4.0 开放获取论文的 9 页可编辑中文示例、speaker notes、素材清单、QA 报告和真实渲染预览。
- 新增 trigger fixtures、forward evaluation 记录，以及 Skill、脚本、插件、文档和示例的自动化测试。

### Changed

- 仓库、Skill ID、插件 ID 与公开产品身份统一更名为 `paper2ppt` / Paper2PPT，不保留兼容别名。
- 默认交付物统一为 `presentation_zh.pptx` 与 `qa_report.md`；只在提取素材时生成 `asset_manifest.md` 和 `assets/`。
- 默认视觉语言改为中性、自适应的学术呈现系统，不绑定期刊品牌。
- 默认面向 15-20 分钟、12-16 页简体中文学术汇报，同时允许用户覆盖语言、听众、时长和模板。

### Removed

- 移除独立模型运行时与 PyPI 发布路线；Paper2PPT 在现有 Agent 客户端内运行，不要求额外模型 API 密钥。
- 移除只输出大纲即可完成、未核验完整来源却声称全文分析、以及缺少 renderer 却声称 visual QA 通过的交付路径。

[0.1.0]: https://github.com/wp-a/paper2ppt/releases/tag/v0.1.0
## Local improvement for the FinTrace test

- Added an evidence-to-visual alignment check for result slides.
- Added a narrative audit that compares each result title, exhibit, source label, and speaker note.
- Added readability checks for figure labels, axes, legends, and partial rankings.
- Added an explicit `Top N of M models` label when a ranking is truncated.
- Added a reusable reference-deck narrative spine with anchor example, benchmark context, findings, robustness checks, training pipeline, aligned before/after metrics, takeaways, and context-dependent resource/discussion slides.
- Added `scripts/narrative_audit.py`, examples, and unit tests for claim-to-evidence completeness, metric context, chart/claim alignment, ranking scope, and minimum visual dimensions.
- Added optional `--reference` preflight input for a reference PDF, PPTX, or slide image.
- Added speaker-notes presence checks and machine-readable JSON audit output for local app integration.
- Added page-indexed PDF text extraction with SHA-256 source fingerprinting, plus a slide evidence audit for excerpt, page, and displayed-number links.
- Kept percentage-valued callouts distinct from plain numbers in the literal numeric audit, including percentage-point wording.
- Added evidence and run-configuration format guidance, and changed the active default slide cap to 12 while keeping it user-adjustable.\n