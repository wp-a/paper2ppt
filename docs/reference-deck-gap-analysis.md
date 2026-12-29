# Reference deck gap analysis

## What was compared

The supplied FinTrace PDF contains 14 embedded slide images with a continuous
navigation system. The images form one coherent reference deck. The surrounding
Chinese text reads like a review or speaker-note layer. This analysis uses the
embedded slides as the visual and narrative benchmark for `wp-a/paper2ppt`.

## What the reference deck does well

- It opens with one concrete failure case before introducing aggregate numbers.
- It explains why a financial task is a chain of decisions, which motivates the
  trajectory-level benchmark.
- It separates benchmark construction, findings, judge-bias checks, training,
  and takeaways with a visible section rhythm.
- Result titles state the conclusion. Each result slide has one dominant exhibit,
  a small interpretation block, and a caveat when the evidence needs one.
- The training section shows a stage pipeline and then compares aligned metrics
  across Base, SFT, and DPO.
- The final slide includes paper, code, and data links. This is useful for a
  public webinar and should remain optional for internal meetings.

## Why generated decks fall short

The original project is a Skill and does not provide a generic renderer or a
structured slide-plan validator. Without an evidence ledger, a model can choose
a visually plausible figure that does not support the title. Without a reference
profile, an optional screenshot or PPTX cannot influence the narrative rhythm.
Speaker notes are required by the contract, but their content was not checked.
The repository also had no explicit input for a reference asset.

## Implemented changes

- Added a reference-deck spine to the Skill for problem, benchmark, findings,
  robustness, training, takeaways, and context-dependent resource/discussion
  slides.
- Added the `--reference` preflight option for a PDF, PPTX, or slide image.
- Added `narrative_audit.py` as a packaged runtime helper. It checks claims,
  evidence, sources, limitations, speaker notes, numeric context, chart/claim
  alignment, ranking scope, and minimum exhibit dimensions.
- Added JSON output for app integration.
- Added FinTrace positive and negative fixtures plus unit tests.
- Synchronized the canonical Skill and plugin mirror and updated repository
  validation to include the new runtime helper.

## Remaining product work

This section records the earlier audit. The desktop form and bounded editable
renderer are now implemented in the development branch. Current status and
unverified areas are maintained in [the goal checklist](goal-status.md).

- Build a non-CLI local UI that collects language, audience, duration, slide cap,
  discussion preference, resource-link preference, and optional references.
- Add a reference-profile extractor that samples colors, section labels, and
  layout archetypes from a PDF/PPTX without copying unsupported content.
- Add a generic editable renderer with reusable primitives for cards, pipelines,
  aligned comparison charts, caveat bands, and progress navigation.
