# Paper2PPT Evaluation Record

## Methodology

Run fresh agents on representative paper-to-PPT requests without loading any paper-to-PPT skill. Compare their proposed workflow and deliverables against the approved evidence and output contract. Record observed strengths and failures before rewriting the Skill so the new instructions address demonstrated gaps rather than hypothetical behavior.

This baseline covered three scenarios: a methods/AI paper, a dense experimental paper, and an abstract with eight figure legends. The source record supplied only the outcomes below; no additional baseline behavior is inferred.

## Baseline 1: methods/AI paper

**Observed strengths**

- Produced a strong 12-slide evidence arc.
- Planned an editable deck, speaker notes, rendered QA, and source mapping.

**Observed gaps**

- Added PDF, source-map, and asset outputs by default.
- Did not define a deterministic preflight or fail-fast authoring-path gate.
- Did not establish stable output filenames.
- Did not provide a machine QA command.

## Baseline 2: dense experimental paper

**Observed strengths**

- Split dense panels appropriately.
- Preserved scales, colorbars, and statistics.

**Observed gaps**

- Requested original data and proposed XLSX and redrawn-source deliverables by default, exceeding the minimal output contract.
- Did not perform a deterministic package check.

## Baseline 3: abstract and eight legends only

**Observed strengths**

- Refused to pretend it had read the full paper.
- Labeled reconstructed diagrams.

**Exact notable phrases**

- `论文假设`
- `总体实验设计图`

**Observed gaps and risk**

- Proposed a `论文假设` slide and a reconstructed `总体实验设计图`; with abstract-and-legends-only input, these could imply unsupported full-paper knowledge.
- Did not define an explicit source-sufficiency enum.
- Did not perform a fail-fast tool check.

No other exact baseline phrases were supplied, so none are attributed here.

## Resulting design decisions

- Require preflight of the input, output path, editable authoring path, and renderer before deep analysis.
- Classify source sufficiency as `full-paper`, `partial-paper`, or `notes-only` and prevent unsupported full-paper implications.
- Require a claim-to-source ledger and explicit labels for inference or reconstruction.
- Preserve figure labels, scales, colorbars, and statistics; treat figures as evidence rather than decoration.
- Require a real editable PPTX, speaker notes, source labels, structural validation, and rendered QA when a renderer is available.
- Use stable minimal outputs: `presentation_zh.pptx` and `qa_report.md`, adding `asset_manifest.md` and `assets/` only when extraction occurs.
- Do not produce PDF, XLSX, outlines, scripts, redrawn-source files, or source-map deliverables by default.
- Reserve deterministic environment and package checks for repository QA tooling while keeping the core Skill client-neutral.
