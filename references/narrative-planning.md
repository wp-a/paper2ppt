# Narrative planning and evidence checks

## Reference-deck patterns

When a reference deck is supplied, extract its narrative patterns separately
from its visual style. A useful starting point for benchmark and agent papers
is the following sequence. Use only stages that the new source paper supports.

1. Anchor the motivation with one concrete task or failure case.
2. Explain why the benchmark or method measures a complete chain rather than a
   single step.
3. Establish the dataset, evaluation population, and training data with a
   compact number card slide.
4. Present findings as a sequence of conclusion-title slides. Each finding
   should pair one main exhibit with a short caveat.
5. Use a separate robustness or judge-bias slide when the ranking could be
   questioned.
6. Show training as a stage-by-stage pipeline, then compare the same metrics
   before and after training on one aligned chart slide.
7. End with three supported takeaways, optional open discussion, then optional
   resource links. Add an appendix only when selected. A research-group talk
   may use discussion questions or proposed next steps, while a public talk may
   use Q&A. Keep these choices adjustable rather than inferred obligations.

Keep the spine flexible. Survey, theory, systems, and qualitative papers may
replace benchmark and training sections with their own evidence-bearing stages.
The generator should preserve the reference deck's pacing and information
hierarchy while rebuilding all text and figures from the source paper.

Record why candidate evidence is kept, omitted or put in the appendix. Evaluate
its role in the research problem, core contribution, conclusions, prerequisites,
audience goal and time budget. Keep only method detail needed to read results.
Use a concrete contrast only if present in the source. Do not invent failure
examples or add a remedy, training or experiment section absent from the paper.
Do not copy reference-paper facts, numbers or terminology into another deck.

The runnable planner supports benchmark, method, dataset, system, theory,
survey and application routes. These are flexible defaults, not fixed outlines.
Record source metadata without adding a mandatory identity-confirmation step.
QR codes are optional source clues, never required inputs.


## Evidence map and numeric audit

Read [the evidence and run-configuration formats](evidence-format.md)
when creating the source index, slide plan, evidence map, or run configuration.

For result slides backed by page-indexed paper text, include a short exact source excerpt and its page/figure/table location in the slide plan. Associate every displayed number with an evidence item using `evidence_index`, metric, population, and unit or score range. Run:

```text
python "<SKILL_DIR>/scripts/evidence_audit.py" PATH/source_index.json PLAN.json --output PATH/evidence_map.json
```

Correct any missing excerpt, page mismatch, or numeric literal mismatch before rendering. This audit checks that the excerpt occurs in the extracted source and that the displayed number occurs in that excerpt. It does not prove that a paraphrased claim is semantically entailed, so content review remains required. If selectable source text is unavailable, use the page image or source view for manual verification and disclose the limitation.


## Narrative audit

Before rendering, write a slide-plan JSON and run
`python "<SKILL_DIR>/scripts/narrative_audit.py" PLAN.json`.
Every result slide needs a claim, the evidence shown, a source, and a limit or
caveat. Numeric claims need a metric and population plus a unit or score range.
Distribution charts cannot be used to support performance claims. A cropped
leaderboard must say `Top N of M`. The audit is a guardrail and does not replace
the audience, language, duration, or visual QA checks.

For a narrow existing-deck audit or repair, load only guidance relevant to the requested change.


### Evidence-to-visual alignment

- Before authoring a result slide, write the claim and the exact visual evidence that supports it in the claim-to-source map.
- Do not use a distribution chart to support a performance claim, or a method diagram to support an outcome claim.
- If the requested conclusion is not directly shown by the selected figure or table, select a supporting exhibit, change the wording to a supported statement, or move the point to speaker notes as a qualified inference.
- Add a short `Evidence shown` and `Limit` entry to the planning record for every result slide.
- Review the slide at presentation size. If figure labels, axes, legends, or table values cannot be read, enlarge, crop, redraw from verified data, or replace the exhibit.
- When showing only the top rows of a ranking, label the exhibit as `Top N of M models` and keep the denominator visible.
- Every numeric callout must name its metric, population, unit or score range, and direction when a reader could otherwise misinterpret it.
- A figure can support a claim only when the figure type matches the claim type. Distribution figures support coverage or composition claims. Performance figures support performance claims. Pipeline figures support process claims.
- A cover may use a paper figure only when its key subject and labels remain recognizable at thumbnail size. Otherwise use a simplified editable concept graphic and move the dense source figure to a content slide.
- If an imported slide is revised, remove or cover the old title, footer, source line, and notes before adding replacements. Do not leave duplicate page furniture in the exported deck.
