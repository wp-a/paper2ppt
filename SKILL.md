---
name: paper2ppt
description: >-
  Use when a user wants an editable PowerPoint or PPTX made from a scientific or academic paper, paper PDF, DOI, PMID, arXiv link, article text, abstract with figure legends, or research notes for a journal club, group meeting, lab meeting, paper sharing, thesis seminar, or research talk; also when they ask for 论文转PPT, 文献汇报, 组会PPT, or 论文解读PPT. Not for general-purpose slide decks, business presentations, slide-image reconstruction, or paper-search-only requests.
---

# Paper2PPT

## Output requirements

- Create an editable `.pptx` when authoring exists and continue beyond the outline.
- Default to Simplified Chinese, a 12-slide total cap, and 15-20 minutes unless requested otherwise.
- Add speaker notes and source labels to every result slide.
- Do not fabricate claims, values, mechanisms, methods, figures, or citations.

## Application and planning

Read [application](references/application.md) for the desktop form, portable model interface or Agent prepare/finalize workflow. Use helpers relative to SKILL_DIR.

Confirm slide/notes languages, audience, goal, setting, duration, cap, discussion, resources, appendix and optional reference. Explain discussion as the open questions/exchange period. Suggest 7–9/10–12/13–16 pages for 10/20/30 minutes. Never silently raise the cap.

Read [narrative planning](references/narrative-planning.md) when planning evidence, adapting reference style or auditing numbers. Use question-led, finding-led content, seven flexible paper routes and explicit keep/omit/appendix reasons. Reference material supplies style only.

For A/B tests use fresh independent tasks. Never reuse prior decks or paper-specific scripts as a fresh run. Disclose incomplete isolation.

## Preflight

Resolve `<SKILL_DIR>` to this loaded `SKILL.md`'s directory. Claude Code provides `${CLAUDE_SKILL_DIR}` and Codex provides the absolute path in its available-skills entry. Never locate helpers from the current working directory. Before analysis, run `python "<SKILL_DIR>/scripts/preflight.py" INPUT --output PATH --json`. Add `--create-output` deliberately. Use `--native-authoring` or `--native-pdf` only after confirming equivalent authoring or extraction. Neither bypasses source/output failures. Verify audience, duration, language, template, and source sufficiency.

## Source sufficiency

Classify source sufficiency as `full-paper`, `partial-paper`, or `notes-only` and record it in `qa_report.md`.

Never imply unsupported full-paper knowledge. Reconstruct design, values, mechanisms, or diagrams only when every component and relationship is source-supported. Otherwise omit. Label reconstructions and distinguish them from an original paper figure.

## Core workflow

1. Read [the evidence-first workflow](references/workflow.md) when generating from source, extracting figures, or doing substantive build or revision.
2. Extract only source-supported questions, gaps, design, claims, evidence, validation, limitations, and implications.
3. Build and use a claim-to-source map before drafting slides.
4. Classify the paper. Read [the paper-type routes](references/paper-types.md) when the user has not fixed the narrative or slide plan and the task is not a narrow repair. Otherwise follow the supplied structure or repair scope.
5. Plan one claim per slide. Build with notes and attribution, then run the quality gates.

For a narrow existing-deck audit or repair, load only guidance relevant to the requested change.

## Evidence and attribution

- Treat figures as evidence, not decoration.
- Preserve figure labels, scales, colorbars, statistics, and qualifiers.
- Never use AI-generated imagery as data evidence.
- Give each result slide a conclusion-style title, one claim, a source label, and evidence/limit notes.
- Trace assets by source location, figure or table, panel, crop status, and destination slide.

Read [adaptive slide design](references/slide-design.md) only when designing or revising layouts or correcting visual defects.

## Tool routing

After preflight, read [tool routing](references/tool-routing.md) when selecting or falling back between extraction, authoring, notes, or rendering tools.

## Quality gates

Delivery requires every available quality check below.

1. Verify sources, numbers, labels, marked inferences, and source sufficiency.
2. Reopen the PPTX and verify editability, media, notes, sources, and files.
3. Render every slide when possible and inspect clipping, overlap, readability, contrast, and figures. Otherwise record unavailable visual QA in `qa_report.md`.

Report `pass` only when all three gates pass. Report
`structurally-verified-with-disclosure` only when content and structural QA pass
and visual QA is unavailable solely because no renderer exists. Report `blocked` for
unresolved content/structure, failed editable authoring/reopening, or unresolved
visual failure when a renderer is available.

Read [quality gates](references/quality-gates.md) before final verification or when fixing QA failures.

## Output contract

Deliver the following files.

- `presentation_zh.pptx` by default, or `presentation_<language-code>.pptx` when the user explicitly requests another language
- `qa_report.md`
- `asset_manifest.md` and `assets/` only when assets are extracted.

Also save evidence_map.json, content_selection.json and run_config.yaml. Embed notes. Separate Markdown notes are opt-in. No default PDF/XLSX deliverables. The application names its deck presentation.pptx.
