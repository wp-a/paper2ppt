# Evidence and Run-Configuration Formats

Use this reference when creating the page-indexed source file, slide plan, evidence map, or run configuration. Keep the slide plan and extracted source index as working files. The delivered evidence map should contain the conclusion, source location, compact summary, excerpt hash, and numeric checks without copying long paper passages.

## Page-indexed source file

`extract_source.py` writes a JSON document with this shape:

```json
{
  "schema_version": 1,
  "source": {
    "file_name": "paper.pdf",
    "sha256": "<sha256>",
    "page_count": 2,
    "metadata": {"title": "Paper title", "author": "Author list"},
    "empty_text_pages": []
  },
  "pages": [
    {"page": 1, "text": "Selectable text extracted from page 1"},
    {"page": 2, "text": "Selectable text extracted from page 2"}
  ]
}
```

The source index stores a file name and fingerprint, not an absolute local path. Empty text pages indicate that text extraction did not recover content from those pages. Use the original page image for manual verification when needed.

## Slide-plan evidence

Each result slide should use exact source excerpts as working evidence and keep the visible claim in its own field:

```json
{
  "title": "The evaluation covers 800 expert-checked queries",
  "kind": "result",
  "claim": "The benchmark's evaluation set contains 800 expert-checked queries",
  "source": "Section 2.1 and Figure 1",
  "evidence": [
    {
      "excerpt": "An exact, short excerpt from the paper text.",
      "summary": "The evaluation set was filtered and checked by experts.",
      "support_level": "direct",
      "source_location": {"page": 3, "section": "2.1", "figure": "Figure 1"}
    }
  ],
  "numbers": [
    {
      "value": 800,
      "metric": "evaluation queries",
      "population": "FinTrace evaluation set",
      "unit": "queries",
      "evidence_index": 0
    }
  ],
  "limit": "The count describes the evaluation set and does not imply full coverage of real-world finance.",
  "speaker_notes": "Explain how the candidate pool was reduced to the evaluation set."
}
```

`evidence_index` is zero-based and points to the supporting item in `evidence`. Whitespace differences caused by PDF extraction are normalized during matching. A cited page must contain the full normalized excerpt. Each number must be present in its referenced excerpt. `support_level` can be `direct`, `author_interpretation`, or `inference`.

The audit proves literal excerpt and number presence only. It cannot prove that a paraphrase follows from the excerpt, that a figure was interpreted correctly, or that no omitted caveat changes the meaning.

## Evidence map

Run `evidence_audit.py` to produce `evidence_map.json`. A successful entry records the slide number, claim, source label, evidence summary, page/figure/table location, SHA-256 hash of the normalized excerpt, support level, and literal-match status for each displayed number. The top level records the source file fingerprint and audit errors. The map is generated from the final slide plan and should be rerun after slide content changes.

## Run configuration

Write a concise `run_config.yaml` for each deck. For example:

```yaml
schema_version: 1
source:
  file_name: paper.pdf
  sha256: <sha256>
paper_type: benchmark
sharing:
  language: zh
  audience: research_group
  purpose: paper_discussion
  duration_minutes: 20
  slide_cap: 12
  open_discussion: true
  resource_links: false
  appendix: false
reference:
  supplied: false
  visual_style_used: false
speaker_notes: embedded_in_pptx
```

Record only choices and source identity needed to reproduce the run. Do not put API keys, access tokens, private user data, or absolute paths in this file. If a user has not selected a value and it does not materially change the deck, record the chosen default.
