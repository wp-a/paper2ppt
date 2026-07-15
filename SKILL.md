---
name: paper2ppt
description: >-
  Use when a user wants an editable PowerPoint or PPTX made from a scientific or academic paper, paper PDF, DOI, PMID, arXiv link, article text, abstract with figure legends, or research notes for a journal club, group meeting, lab meeting, paper sharing, thesis seminar, or research talk; also when they ask for 论文转PPT, 文献汇报, 组会PPT, or 论文解读PPT. Not for general-purpose slide decks, business presentations, slide-image reconstruction, or paper-search-only requests.
---

# Paper2PPT

## Non-negotiable output

- Create an editable `.pptx`; never stop at an outline when authoring tooling exists.
- Default to Simplified Chinese, 12-16 slides, and 15-20 minutes; adapt to the request.
- Add speaker notes and a source label to every result slide.
- Do not fabricate claims, values, mechanisms, methods, figures, or citations.

## Preflight

Run `python scripts/preflight.py INPUT --output PATH --json` here before analysis. Add `--create-output` deliberately. When only `python-pptx` or local-PDF PyMuPDF is missing, use `--native-authoring` or `--native-pdf` respectively after confirming editable-PPTX+notes+QA or page-grounded extraction; neither overrides source or output failures. Verify audience, duration, language, template, and source sufficiency.

## Source sufficiency

Classify source sufficiency as `full-paper` for a readable article, `partial-paper` for selected content, or `notes-only` for summaries without the article. Record it in the QA report.

Never imply unsupported full-paper knowledge. Do not reconstruct experimental design, values, or mechanisms unless supported. Create a reconstructed explanatory diagram only when every component and relationship is source-supported; otherwise omit it. Label permitted reconstructions and distinguish them from an original paper figure.

## Core workflow

1. Read [the evidence-first workflow](references/workflow.md) when generating from source, extracting figures, or doing substantive build or revision.
2. Extract the question, gap, design, claims, evidence, validation, limitations, and implications allowed by source sufficiency.
3. Build and use a claim-to-source map before drafting slides.
4. Classify the paper. Read [the paper-type routes](references/paper-types.md) when the user has not fixed the narrative or slide plan and the task is not a narrow repair; otherwise follow the supplied structure or repair scope.
5. Plan one main claim per slide, build the deck, add notes and attribution, then revise through the quality gates.

For a narrow existing-deck audit or repair, load only guidance relevant to the requested change.

## Evidence and attribution

- Treat figures as evidence, not decoration.
- Preserve labels, scales, colorbars, statistics, and qualifiers.
- Never use AI-generated imagery as data evidence.
- Give each result slide a conclusion-style title, one claim, a source label, and notes explaining evidence and limits.
- Trace assets by source location, figure or table, panel, crop status, and destination slide.

Read [adaptive slide design](references/slide-design.md) only when designing or revising layouts or correcting visual defects.

## Tool routing

Prefer available presentation tools; otherwise use cross-platform PyMuPDF and Pillow for extraction and `python-pptx` for authoring. Install dependencies only when permitted.

After preflight, read [tool routing](references/tool-routing.md) when selecting or falling back between extraction, authoring, notes, or rendering tools.

## Quality gates

Run all available gates before delivery:

1. Check content: source alignment, numbers, labels, marked inferences, and source sufficiency.
2. Reopen the PPTX; confirm editability, media, notes, source labels, and files.
3. If possible, render every slide and inspect clipping, overlap, readability, contrast, and figures. Otherwise record missing visual QA in `qa_report.md`.

Read [quality gates](references/quality-gates.md) before final verification or when fixing QA failures.

## Output contract

Create only:

- `presentation_zh.pptx` by default, or `presentation_<language-code>.pptx` when the user explicitly requests another language;
- `qa_report.md`;
- `asset_manifest.md` and `assets/` only when assets are extracted.

Do not create a PDF, XLSX, outline, script, or source-map deliverable by default.

## Failure handling

- On access failure, request a local PDF; do not bypass access controls.
- Use OCR only after ordinary text extraction fails.
- With partial material, narrow claims and mark uncertainty.
- If an optional template is invalid, use a neutral academic layout; stop only when the template is mandatory.
- If no editable authoring path exists, fail before extensive analysis and state the missing capability.

## Completion checklist

- [ ] Confirm the PPTX opens and matches language, duration, and audience.
- [ ] Record source sufficiency and the claim-to-source map outcome.
- [ ] Verify every result slide's claim, source label, figure integrity, and speaker notes.
- [ ] Complete content, structural, and available visual QA.
- [ ] Deliver only the minimal outputs and disclose every unresolved limitation in `qa_report.md`.
