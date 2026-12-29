#!/usr/bin/env python3
"""Extract page-indexed text and a stable fingerprint from a source PDF."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any


def extract_source(pdf_path: Path) -> dict[str, Any]:
    """Return page text and basic metadata without altering the source PDF."""
    try:
        import pymupdf
    except ImportError as error:  # pragma: no cover - depends on runtime setup
        raise RuntimeError("PyMuPDF 1.24 or newer is required for PDF extraction") from error

    raw = pdf_path.read_bytes()
    with pymupdf.open(stream=raw, filetype="pdf") as document:
        metadata = document.metadata or {}
        pages = [
            {"page": index + 1, "text": page.get_text("text")}
            for index, page in enumerate(document)
        ]
        return {
            "schema_version": 1,
            "source": {
                "file_name": pdf_path.name,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "page_count": len(pages),
                "metadata": {
                    key: metadata.get(key)
                    for key in ("title", "author", "subject", "keywords", "creationDate")
                    if metadata.get(key)
                },
                "empty_text_pages": [page["page"] for page in pages if not page["text"].strip()],
            },
            "pages": pages,
        }


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="source PDF")
    parser.add_argument("--output", required=True, type=Path, help="page-index JSON path")
    args = parser.parse_args(argv)
    if not args.pdf.is_file():
        print(f"ERROR: source PDF does not exist: {args.pdf}", file=sys.stderr)
        return 2
    try:
        payload = extract_source(args.pdf)
        write_json_atomic(args.output, payload)
    except Exception as error:
        print(f"ERROR: PDF extraction failed: {error}", file=sys.stderr)
        return 1
    print(
        f"Extracted {payload['source']['page_count']} pages from "
        f"{args.pdf.name} to {args.output}"
    )
    if payload["source"]["empty_text_pages"]:
        pages = ", ".join(map(str, payload["source"]["empty_text_pages"]))
        print(f"WARN: no selectable text was extracted from page(s) {pages}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
