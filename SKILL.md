---
name: paper2ppt
description: >-
  Use when a user wants an editable PowerPoint or PPTX made from a scientific or academic paper, paper PDF, DOI, PMID, arXiv link, article text, abstract with figure legends, or research notes for a journal club, group meeting, lab meeting, paper sharing, thesis seminar, or research talk; also when they ask for 论文转PPT, 文献汇报, 组会PPT, or 论文解读PPT. Not for general-purpose slide decks, business presentations, slide-image reconstruction, or paper-search-only requests.
---

# Paper2PPT

Turn evidence into a concise presentation. Distinguish evidence, author interpretation, and inference.

## Non-negotiable output

- Create an editable `.pptx`; never stop at an outline when authoring tooling exists.
- Default to Simplified Chinese and 12-16 slides for a 15-20 minute report. Adapt language, length, depth, and format to the user's request.
- Include speaker notes and a source label on every result slide.
- Do not fabricate claims, values, mechanisms, methods, figures, or citations.

## Preflight

Before deep analysis, verify:

- the input is accessible and identify its type;
- duration, audience, language, and optional template;
- source sufficiency and the intended output path;
- an editable PPTX authoring path;
- whether a renderer is available for visual QA.

Fail early when no editable PPTX path exists. Ask only for missing choices that materially change the deck.

## Source sufficiency

Classify source sufficiency as `full-paper`, `partial-paper`, or `notes-only` and record it in the QA report.

- Treat a readable full article as `full-paper`.
- Treat an abstract, selected sections, or abstract plus legends as `partial-paper`.
- Treat user summaries or reading notes without the underlying article as `notes-only`.

Never imply unsupported full-paper knowledge. Do not reconstruct experimental design, values, or mechanisms unless supported. Create a reconstructed explanatory diagram only when every component and relationship is source-supported; otherwise omit it. Label permitted reconstructions and distinguish them from an original paper figure.

## Core workflow

1. Read [the evidence-first workflow](references/workflow.md) when generating from source, extracting figures, or doing substantive build or revision.
2. Extract the research question, gap, design, main claims, evidence, validation, limitations, and implications permitted by source sufficiency.
3. Build and use a claim-to-source map before drafting slides.
4. Classify the paper. Read [the paper-type routes](references/paper-types.md) when the user has not fixed the narrative or slide plan; skip it for a user-supplied structure or narrow repair.
5. Plan one main claim per slide, build the deck, add notes and attribution, then revise through the quality gates.

For a narrow existing-deck audit or repair, load only guidance relevant to the requested change.

## Evidence and attribution

- Treat figures as evidence, not decoration.
- Preserve labels, scales, axes, colorbars, statistics, and qualifiers when cropping or resizing.
- Never use AI-generated imagery as data evidence.
- Give each result slide a conclusion-style title, one main claim, a source label, and speaker notes explaining the evidence and limits.
- Trace extracted assets by paper location, figure or table identifier, panel, crop status, and destination slide.

## Tool routing

Use the best client-available authoring and rendering tools. Prefer existing presentation capabilities; otherwise use cross-platform PyMuPDF and Pillow for extraction and `python-pptx` for authoring. Install dependencies only when permitted.

## Quality gates

Run all available gates before delivery:

1. Check content: claims match sources, numbers and labels are accurate, inferences are marked, and source sufficiency is respected.
2. Check structure: reopen the PPTX, confirm slide count, editability, media relationships, speaker notes, source labels, and expected files.
3. When a renderer is available, render every slide and inspect clipping, overlap, readability, contrast, and figures. Otherwise document missing visual QA in `qa_report.md`.

## Output contract

Create only:

- `presentation_zh.pptx`;
- `qa_report.md`;
- `asset_manifest.md` and `assets/` only when assets are extracted.

Do not create a PDF, XLSX, outline, script, or source-map deliverable by default.

## Failure handling

- On a paywall or access failure, request a local PDF; do not bypass access controls.
- Use OCR only after ordinary text extraction fails.
- If only partial material exists, narrow claims and mark uncertainty instead of filling gaps.
- If an optional template is invalid, use a neutral academic layout; stop only when the template is mandatory.
- If no editable authoring path exists, fail before extensive analysis and state the missing capability.

## Completion checklist

- [ ] Confirm the editable PPTX opens and matches the requested language, duration, and audience.
- [ ] Record source sufficiency and the claim-to-source map outcome.
- [ ] Verify every result slide's claim, source label, figure integrity, and speaker notes.
- [ ] Complete content, structural, and available rendered visual QA.
- [ ] Deliver only the minimal outputs and disclose every unresolved limitation in `qa_report.md`.
