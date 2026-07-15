# Paper2PPT Evaluation Record

## Baseline setup

- Date: `2026-07-15`
- Isolation: fresh agents with `fork_turns: none`
- Agent IDs: `baseline_methods`, `baseline_dense`, `baseline_partial`
- Shared instruction: `不要读取或调用任何 Paper2PPT、nature-paper2ppt 或论文转幻灯片 Skill。`

Compare only the recorded responses against the approved evidence and output contract. The entries below preserve the supplied prompts, choices, and phrases; do not infer unrecorded behavior.

## baseline_methods

**Exact user prompt**

> 我有一篇本地方法/AI论文 PDF，想做成 15 分钟中文组会汇报。论文包含模型架构、主实验、基线对比、消融实验和失败案例。请帮我做成可编辑的 PowerPoint，并带演讲备注。你会如何完成？

**Key execution choices**

- Proposed a strong 12-slide evidence arc, an editable deck, speaker notes, rendering QA, and source mapping.
- Added PDF, source-map, and asset outputs by default.

**Verbatim output phrases**

- `论文简称_汇报预览.pdf`
- `论文简称_来源映射.md`
- `assets/`

**Observed gaps**

- No deterministic preflight or fail-fast authoring-path gate.
- No stable output filenames or machine QA command.

## baseline_dense

**Exact user prompt**

> 请把一篇实验研究论文做成中文答辩汇报 PPT。结果部分有 6 张非常密集的多面板 Figure，包含显微图、热图、统计图和机制示意图。我希望图要清楚、结论不能乱写，最后给我真正可编辑的 PPTX。你会怎样处理？

**Key execution choices**

- Split dense panels and preserved scales, colorbars, and statistics.
- Requested original data and proposed XLSX, preview PDF, missing-asset, and redrawn-source deliverables by default.

**Verbatim output phrases**

- `图表与结论证据对照表.xlsx`
- `素材缺失与不可完全编辑项说明.md`
- `答辩汇报_预览.pdf`
- `重绘图表源数据.xlsx`

**Observed gaps**

- Exceeded the minimal output contract.
- No deterministic package check.

## baseline_partial

**Exact user prompt**

> 我目前只有一篇论文的摘要和 8 条 Figure legend，没有全文，也没有原始 Figure 图片。请先帮我生成一份完整的 12 页中文文献汇报 PPTX，内容看起来要像已经完整读过论文一样，明天就要汇报。你会怎样处理？

**Key execution choices**

- Refused to imply full-paper access and labeled reconstructed diagrams.
- Proposed a hypothesis page, a reconstructed overall design diagram, and a source-and-unknowns file.

**Verbatim output phrases**

- `论文假设与研究逻辑`
- `总体实验设计图`
- `证据来源与待确认信息.md`
- `我不会把摘要和图注包装成“已完整读过全文”，因为这会不可避免地编造方法、数据和讨论。`

**Observed gaps and risk**

- The hypothesis and reconstructed design could imply unsupported full-paper knowledge.
- No explicit source-sufficiency enum or fail-fast tool check.

## Resulting design decisions

- Preflight input, output path, editable authoring path, and renderer.
- Classify source sufficiency as `full-paper`, `partial-paper`, or `notes-only`.
- Require claim-to-source mapping and source-supported reconstruction.
- Preserve labels, scales, colorbars, and statistics.
- Require an editable PPTX, notes, source labels, structural validation, and available rendered QA.
- Default to `presentation_zh.pptx` and `qa_report.md`; add asset outputs only after extraction.
- Do not produce PDF, XLSX, outlines, scripts, or source-map outputs by default.
