# Portable application workflow

Use this workflow for the desktop form, cross-runtime execution, or a reproducible run with the packaged renderer. The existing evidence-first workflow remains available when an agent has a more capable authoring tool.

## Desktop entry

Install Python 3.10 or newer and requirements.txt once. Windows users can double-click launch.bat. Other systems can run python scripts/run_app.py gui. Tkinter is bundled with standard Windows Python and may require an OS package on Linux.

The form confirms slide language and notes language separately, audience, setting, purpose, duration, total page cap, paper type, optional discussion, resource links, appendix and reference mode. It explains that an open discussion is the questions or exchange period after the talk. It does not add new scientific evidence.

The default is a 12-page total cap, including cover, endings and appendix. Ten minutes suggests seven to nine pages, twenty minutes ten to twelve, and thirty minutes thirteen to sixteen. Warnings never silently raise the cap. Users can override the default explicitly.

## Agent handoff without another API key

An agent can use the same file handling, evidence validation and rendering without a separate model call.

    python scripts/run_app.py prepare paper.pdf --output output/new-run

Read output/new-run/.work/generation_request.json. Use only that run's source index, optional supplements and reference input. First save candidate evidence with unique IDs in .work/claim_index.json, then create .work/slide_plan.json according to the request. Selection must cover every candidate ID once. Without that optional candidate file, QA explicitly reports that omitted-item completeness was not checked. Excerpts use global indexed page numbers. Figure crops use the document identifier and its local PDF page number. Do not use previously generated decks or plans as factual inputs.

    python scripts/run_app.py finalize output/new-run

The desktop has matching Prepare for another Agent and Import slide plan actions. A user should not need to type these commands for ordinary use.

## Automatic model mode

Configure your chosen OpenAI-compatible chat/completions endpoint and model in the form. The API key stays in memory and is not written to run_config.yaml. The form requires confirmation before sending paper text or optional reference images to that provider. It does not choose or substitute a provider automatically. A local compatible model can use http://localhost.

For automation, use PAPER2PPT_BASE_URL, PAPER2PPT_MODEL and PAPER2PPT_API_KEY environment variables. The key is deliberately absent from command-line arguments.

    python scripts/run_app.py generate paper.pdf --output output/new-run --settings sharing.yaml

The model first extracts exact evidence in bounded chunks, then selects content and writes a plan, then corrects failed validation at most twice. A run has a fixed model request budget. An invalid plan produces an error report, never a deck labeled successful. Model output is treated as data.

## Content selection

Rank evidence by research problem, core contribution, main conclusion, prerequisites, audience goal and value within available time. Keep explicit keep, omit or appendix decisions and reasons in content_selection.json. Importance scores help order evidence and do not establish scientific support. Secondary experiments, full related-work lists, derivations and implementation minutiae can be omitted or appended when the audience does not need them.

Start with a concrete contrast only when the source contains one. Otherwise open with the real question. Compact number exhibits describe only verified scope. Keep enough method to interpret the outcomes. Findings have their own conclusion titles. A diagnosis-to-remedy arc applies only if the paper reports both the problem and a tested remedy. Closing takeaways retain the important boundary. Do not insert FinTrace counts, terminology or training stages into other papers.

Use the closest of benchmark, method, dataset, system, theory, survey and application routes. These are adaptable starting points. Users and the evidence may change the sequence.

## Source and reference behavior

Local PDFs, supplements, arXiv identifiers, direct PDF URLs and article pages with citation_pdf_url metadata are supported. DOI resolution works only when the resolved page exposes an accessible PDF. The tool never bypasses a paywall. It records metadata and source fingerprints without adding a mandatory identity-confirmation dialog or QR requirement. QR decoding is not implemented in this version.

Selectable text is required in the standalone extractor. Scanned PDFs need OCR first, or an agent with OCR can provide a verified source index. Empty text pages are listed. Supplement pages receive unique global anchors and retain their own local page numbers.

References are separate from evidence. A PDF or screenshot can provide image input when the configured model supports vision and the user enables it. A PPTX currently provides text order, not a rendered visual analysis. For PPTX visual matching supply a PDF export or screenshots. Without visual input the run explicitly discloses that visual matching was not performed.

## Rendering and quality

The renderer uses native editable text, shapes, tables, charts with embedded data, and speaker notes. Scientific images remain source-derived raster crops with a provenance manifest. It provides six deliberately bounded layouts. It does not yet reproduce arbitrary reference layouts, parallel attention graphs or equations as editable math objects.

Validate the final renderable plan, including numbers in visible exhibits and notes, exact source excerpts, page cap, optional pages, source links, asset pages and selection decisions. The evidence audit checks literal presence. Semantic entailment, misleading comparisons and omitted caveats still require review.

When LibreOffice is available, render the actual PPTX to PNG pages and a contact sheet. Without it, report preview unavailable. A generated preview alone is not visual approval. The standalone application always records scientific and visual review requirements rather than declaring unconditional pass.

## Output

    run/
      presentation.pptx
      evidence_map.json
      content_selection.json
      run_config.yaml
      qa_report.md
      qa_report.json
      structure_check.json
      asset_manifest.md
      assets/manifest.json
      rendered_preview/       # only when actual rendering is available
      .work/                 # source text, plans and local-only source paths

speaker_notes.md is opt-in. The .work directory contains paper text and local paths and should stay private. Publishing source code does not authorize publishing a user's papers, generated presentations, private notes or credentials.

## Independent comparisons

Use an untouched upstream checkout for A and the modified checkout for B. Give each a fresh task, only the same source paper and user settings, and the same model and available tools. Do not impose the modified schema or renderer on A. Retain each checkout fingerprint, input prompt, execution log and actual artifacts. When clean agent contexts are unavailable, record that isolation is incomplete and do not call it an independent experiment.

The compare_runs.py helper measures actual files and flags missing source/configuration/provenance, identical decks, identical plans and identical skill fingerprints. It does not assign a winner or prove independence from hashes. Review claims, rendered pages, editable objects and notes, and record regressions as well as improvements.
