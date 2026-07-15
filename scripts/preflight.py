#!/usr/bin/env python3
"""Validate Paper2PPT inputs, output access, and local runtime capabilities."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
from typing import Any


LOCAL_KINDS = {
    ".pdf": "pdf",
    ".md": "markdown",
    ".markdown": "markdown",
    ".txt": "text",
    ".pptx": "pptx-template",
}
DOI = re.compile(r"^(?:doi:\s*)?(10\.\d{4,9}/\S+)$", re.IGNORECASE)
DOI_URL = re.compile(
    r"^https?://(?:dx\.)?doi\.org/(10\.\d{4,9}/\S+)$", re.IGNORECASE
)
ARXIV_ID = re.compile(
    r"^(?:arxiv:\s*)?((?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z-]+)?/\d{7})(?:v\d+)?)$",
    re.IGNORECASE,
)
ARXIV_URL = re.compile(
    r"^https?://(?:www\.)?arxiv\.org/(?:abs|pdf)/"
    r"((?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[a-z-]+)?/\d{7})(?:v\d+)?)"
    r"(?:\.pdf)?(?:[?#].*)?$",
    re.IGNORECASE,
)
PMID = re.compile(r"^(?:pmid:\s*)?(\d{1,9})$", re.IGNORECASE)
PMCID = re.compile(r"^(?:pmcid:\s*)?(PMC\d+)$", re.IGNORECASE)
HTTP_URL = re.compile(r"^https?://\S+$", re.IGNORECASE)


def _module_available(*names: str) -> bool:
    """Detect a top-level module without importing package code."""
    for name in names:
        try:
            if importlib.util.find_spec(name) is not None:
                return True
        except (ImportError, ModuleNotFoundError, ValueError):
            continue
    return False


def detect_capabilities() -> dict[str, bool | None]:
    renderer = shutil.which("libreoffice") or shutil.which("soffice")
    return {
        "pymupdf": _module_available("pymupdf", "fitz"),
        "pillow": _module_available("PIL"),
        "python_pptx": _module_available("pptx"),
        "renderer": True if renderer else None,
    }


def classify_source(value: str) -> tuple[dict[str, Any], list[str], list[str]]:
    raw = value.strip()
    warnings: list[str] = []
    errors: list[str] = []

    remote_match = DOI_URL.fullmatch(raw) or DOI.fullmatch(raw)
    if remote_match:
        source = {"kind": "doi", "value": remote_match.group(1), "available": None}
    else:
        remote_match = ARXIV_URL.fullmatch(raw) or ARXIV_ID.fullmatch(raw)
        if remote_match:
            source = {
                "kind": "arxiv",
                "value": remote_match.group(1),
                "available": None,
            }
        else:
            remote_match = PMID.fullmatch(raw)
            if remote_match:
                source = {
                    "kind": "pmid",
                    "value": remote_match.group(1),
                    "available": None,
                }
            else:
                remote_match = PMCID.fullmatch(raw)
                if remote_match:
                    source = {
                        "kind": "pmcid",
                        "value": remote_match.group(1).upper(),
                        "available": None,
                    }
                elif HTTP_URL.fullmatch(raw):
                    source = {"kind": "url", "value": raw, "available": None}
                else:
                    return classify_local_source(raw)

    warnings.append(
        "Remote input was recognized but not fetched; resolve its availability "
        "with the active agent before analysis."
    )
    return source, warnings, errors


def classify_local_source(
    value: str,
) -> tuple[dict[str, Any], list[str], list[str]]:
    path = Path(value).expanduser().resolve(strict=False)
    kind = LOCAL_KINDS.get(path.suffix.lower(), "unsupported")
    available = path.is_file()
    source = {"kind": kind, "value": str(path), "available": available}
    warnings: list[str] = []
    errors: list[str] = []

    if kind == "unsupported":
        errors.append(
            "Input is unsupported; use a PDF, Markdown/text file, PPTX template, "
            "DOI, PMID/PMCID, arXiv ID, or HTTP(S) URL."
        )
    elif not available:
        errors.append(f"Local input does not exist or is not a file: {path}")
    return source, warnings, errors


def check_output(
    value: str, *, create: bool, allow_creation: bool
) -> tuple[dict[str, Any], list[str]]:
    path = Path(value).expanduser().resolve(strict=False)
    errors: list[str] = []

    if path.exists():
        if not path.is_dir():
            errors.append(f"Output path is not a directory: {path}")
            return {"path": str(path), "writable": False}, errors
    elif create and allow_creation:
        try:
            path.mkdir(parents=True, exist_ok=False)
        except OSError as error:
            errors.append(f"Could not create output directory {path}: {error}")
            return {"path": str(path), "writable": False}, errors
    elif create:
        errors.append(
            "Output directory was not created because an earlier preflight check failed: "
            f"{path}"
        )
        return {"path": str(path), "writable": False}, errors
    else:
        errors.append(
            f"Output directory does not exist: {path}; rerun with --create-output "
            "to create it."
        )
        return {"path": str(path), "writable": False}, errors

    writable = os.access(path, os.W_OK | os.X_OK)
    if not writable:
        errors.append(f"Output directory is not writable: {path}")
    return {"path": str(path), "writable": writable}, errors


def preflight(
    input_value: str, output_value: str, *, create_output: bool = False
) -> dict[str, Any]:
    source, warnings, errors = classify_source(input_value)
    capabilities = detect_capabilities()

    if not capabilities["python_pptx"]:
        errors.append(
            "Editable PPTX authoring is unavailable; install python-pptx 1.0.2 or newer."
        )
    if source["kind"] == "pdf" and source["available"] and not capabilities["pymupdf"]:
        errors.append("PDF extraction is unavailable; install PyMuPDF 1.24 or newer.")
    if capabilities["renderer"] is None:
        warnings.append(
            "No LibreOffice/soffice renderer was detected; visual QA must be "
            "reported as unavailable unless the active environment provides a renderer."
        )

    output, output_errors = check_output(
        output_value,
        create=create_output,
        allow_creation=not errors,
    )
    errors.extend(output_errors)
    return {
        "ok": not errors,
        "source": source,
        "output": output,
        "capabilities": capabilities,
        "warnings": warnings,
        "errors": errors,
    }


def _human_report(result: dict[str, Any]) -> str:
    lines = [f"Paper2PPT preflight: {'OK' if result['ok'] else 'FAILED'}"]
    source = result["source"]
    lines.append(
        f"Source: {source['kind']} ({source['value']}), available={source['available']}"
    )
    output = result["output"]
    lines.append(f"Output: {output['path']}, writable={output['writable']}")
    capabilities = result["capabilities"]
    lines.append(
        "Capabilities: "
        + ", ".join(f"{name}={value}" for name, value in capabilities.items())
    )
    lines.extend(f"Warning: {warning}" for warning in result["warnings"])
    lines.extend(f"Error: {error}" for error in result["errors"])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a Paper2PPT source, output directory, and local capabilities."
    )
    parser.add_argument("input", metavar="INPUT")
    parser.add_argument("--output", required=True, metavar="PATH")
    parser.add_argument(
        "--create-output",
        action="store_true",
        help="Create the output directory and missing parents after other checks pass.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Write the stable machine-readable result to stdout.",
    )
    args = parser.parse_args(argv)

    result = preflight(
        args.input,
        args.output,
        create_output=args.create_output,
    )
    if args.as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(_human_report(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
