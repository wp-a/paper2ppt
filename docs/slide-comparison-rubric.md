# Slide-Deck Comparison Protocol

Use this protocol when comparing Paper2PPT with another paper-to-slide workflow. It is designed for actual PPTX outputs, not planning responses.

## Matched run setup

- Use the same paper file, supplementary files, user prompt, audience, language, speaking time, slide cap, and template conditions for both workflows.
- Start each workflow in a clean, independent run. Do not give either workflow the other's output, previous notes, or a reference deck unless the experiment specifically tests reference-deck input.
- If testing reference-deck support, run a separate labeled experiment and provide the same reference file to both workflows when both accept it. Otherwise report that feature as an unpaired capability test.
- Keep model version and available authoring/rendering tools the same where possible. Record differences that cannot be controlled.
- Save the exact input hashes, prompt, output files, settings, tool versions, and QA reports.

## Blind review

Give reviewers decks labeled A and B in randomized order. Include the source paper for factual checks. Review the rendered decks first without tool names, then inspect editability and notes.

## Rating dimensions

Rate each dimension from 1 to 5 and cite slide numbers or source locations for the rating.

| Dimension | What to inspect |
|---|---|
| Scientific fidelity | Claims and numeric values match the paper, with scope and limitations retained. |
| Evidence traceability | Important claims and figures can be followed to a page, figure, table, or panel. |
| Narrative | The deck has a clear question, logical progression, well-paced findings, and a useful conclusion. |
| Figure handling | Original figures are readable and faithfully cropped, or reconstructed visuals are accurate and clearly identified. |
| Visual communication | Projected-size readability, hierarchy, contrast, alignment, density, and consistency. |
| Editability | Text, diagrams, and charts use editable objects where appropriate, and embedded source figures remain usable. |
| Speaker notes | Notes are present, clear, appropriately timed, and aligned with the visible evidence. |
| Scenario fit | Language, audience, duration, page cap, discussion, and resource-link choices fit the request. |

## Objective checks

Record for each deck:

- Slide count and dimensions.
- Whether the PPTX opens and whether speaker notes exist on each slide.
- Count of source figures used, editable charts/diagrams, and slides with legibility or clipping issues.
- Number of checked factual claims, numeric mismatches, missing citations, and unsupported claims.
- Whether a source/evidence map and run configuration were produced and match the deck.
- Whether the final render was inspected at presentation size.

## Conclusion format

For each dimension, report the relative advantage with concrete slide examples. Separate objective findings from reviewer preference. Include defects and trade-offs for both decks. State “no clear difference” when the evidence does not support a winner. Do not infer overall improvement from a single aesthetic preference or from passing structural checks alone.
