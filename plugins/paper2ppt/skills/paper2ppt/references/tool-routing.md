# Tool routing

Route by discovered capability, not by client name. Codex and Claude Code may expose different tools, so inspect the active environment before committing to an extraction, authoring, notes, or rendering path.

## Route in order

1. Inspect available skills and tools, the source type, the user template, output policy, and installed executables during preflight.
2. If a native presentation artifact capability can create an editable PPTX, write speaker notes, and support the required QA, read its instructions and use it.
3. For PDF extraction, use a discovered native PDF capability when available. Otherwise use PyMuPDF; use Pillow for pixel-preserving crops without resampling, thumbnails, and contact sheets; prefer PNG or another lossless output when appropriate.
4. If no qualifying native authoring capability exists, use `python-pptx` 1.0.2 or newer. Create editable slides and write notes through `slide.notes_slide.notes_text_frame`.
5. For rendering, prefer an environment-provided renderer, then an existing LibreOffice or `soffice` installation. If neither exists, run structural QA only and disclose that visual QA was unavailable.
6. Fail during preflight when no editable PPTX authoring path exists. Do not perform extensive analysis and then substitute an outline.

Do not assume a platform-specific skill name exists. Select a capability only after inspecting its contract and confirming it satisfies the output requirements.

## Capability matrix

| Need | Preferred capability | Fallback | Accept only when |
| --- | --- | --- | --- |
| Text, metadata, and figures from PDF | Discovered native PDF capability | PyMuPDF | Page references and figure fidelity remain traceable |
| Crops and contact sheets | Native image operation | Pillow | Aspect ratio and source resolution are preserved |
| Editable PPTX authoring | Native presentation artifact capability | `python-pptx` 1.0.2+ | Slides remain object-level editable |
| Speaker notes | Native notes support | `slide.notes_slide.notes_text_frame` | Notes reopen in the PPTX package |
| Slide rendering | Environment renderer | Existing LibreOffice/`soffice` | Every slide can be rendered consistently |
| Structural QA | Native presentation inspector | OOXML ZIP/XML inspection | Media, relationships, notes, dimensions, and bounds are checked |

## Fallback conditions

- Fall back from a native capability when it cannot preserve editability, cannot write notes, omits source labels, or cannot expose an artifact for QA.
- Fall back from native PDF extraction when it cannot return page-grounded text or figures at usable resolution.
- Fall back to structural QA only when authoring succeeds but no renderer is installed or exposed. Record the exact missing capability in `qa_report.md`.
- Stop when the PPTX cannot be authored or reopened, the mandatory template cannot be read, or the available extraction path cannot support the requested claims.

## Portability and dependency rules

- Do not require PowerPoint or Keynote GUI automation.
- Do not hardcode platform-specific font or application paths. Use `pathlib`, discovered executables, installed fonts, and project-local output paths.
- Do not require a separate LLM API key; use the active agent's existing capabilities.
- Do not install packages unless environment policy permits it. Prefer already available dependencies and report any missing requirement during preflight.
- Keep intermediate files inside a project-local working directory and deliver only the output contract.
