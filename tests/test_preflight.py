import json
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
PREFLIGHT = ROOT / "scripts" / "preflight.py"


def run_preflight(
    input_value: str,
    output: Path,
    *extra: str,
    no_site_packages: bool = False,
) -> subprocess.CompletedProcess[str]:
    command = [sys.executable]
    if no_site_packages:
        command.append("-S")
    command.extend(
        [str(PREFLIGHT), input_value, "--output", str(output), "--json", *extra]
    )
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def result_json(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_local_pdf_reports_source_and_capabilities(tmp_path: Path) -> None:
    paper = tmp_path / "paper.pdf"
    paper.write_bytes(b"%PDF-1.7\n")
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(str(paper), output)

    assert result.returncode == 0
    payload = result_json(result)
    assert payload["ok"] is True
    assert payload["source"] == {
        "kind": "pdf",
        "value": str(paper.resolve()),
        "available": True,
    }
    assert payload["output"] == {
        "path": str(output.resolve()),
        "writable": True,
    }
    assert payload["capabilities"]["pymupdf"] is True
    assert payload["capabilities"]["pillow"] is True
    assert payload["capabilities"]["python_pptx"] is True
    assert payload["capabilities"]["renderer"] in (True, None)
    assert payload["errors"] == []


def test_missing_local_input_is_an_error(tmp_path: Path) -> None:
    paper = tmp_path / "missing.pdf"
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(str(paper), output)

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["ok"] is False
    assert payload["source"] == {
        "kind": "pdf",
        "value": str(paper.resolve()),
        "available": False,
    }
    assert any("does not exist" in error for error in payload["errors"])


@pytest.mark.parametrize(
    ("input_value", "kind", "normalized"),
    [
        ("doi:10.1371/journal.pone.0276250", "doi", "10.1371/journal.pone.0276250"),
        ("10.48550/arXiv.2401.12345", "doi", "10.48550/arXiv.2401.12345"),
        ("arXiv:2401.12345v2", "arxiv", "2401.12345v2"),
        ("2401.12345", "arxiv", "2401.12345"),
    ],
)
def test_doi_and_arxiv_are_recognized_as_remote_identifiers(
    tmp_path: Path, input_value: str, kind: str, normalized: str
) -> None:
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(input_value, output)

    assert result.returncode == 0
    payload = result_json(result)
    assert payload["source"] == {
        "kind": kind,
        "value": normalized,
        "available": None,
    }
    assert any("not fetched" in warning for warning in payload["warnings"])


def test_output_parent_is_created_only_with_explicit_flag(tmp_path: Path) -> None:
    notes = tmp_path / "notes.md"
    notes.write_text("# Notes\n", encoding="utf-8")
    output = tmp_path / "nested" / "output"

    without_flag = run_preflight(str(notes), output)

    assert without_flag.returncode == 1
    assert not output.exists()
    assert not output.parent.exists()
    assert result_json(without_flag)["output"]["writable"] is False

    with_flag = run_preflight(str(notes), output, "--create-output")

    assert with_flag.returncode == 0
    assert output.is_dir()
    assert result_json(with_flag)["output"]["writable"] is True


def test_json_result_has_stable_schema(tmp_path: Path) -> None:
    text = tmp_path / "paper.txt"
    text.write_text("paper text\n", encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()

    payload = result_json(run_preflight(str(text), output))

    assert list(payload) == [
        "ok",
        "source",
        "output",
        "capabilities",
        "warnings",
        "errors",
    ]
    assert list(payload["source"]) == ["kind", "value", "available"]
    assert list(payload["output"]) == ["path", "writable"]
    assert list(payload["capabilities"]) == [
        "pymupdf",
        "pillow",
        "python_pptx",
        "renderer",
    ]
    assert isinstance(payload["warnings"], list)
    assert isinstance(payload["errors"], list)


@pytest.mark.parametrize(
    ("input_value", "kind", "normalized"),
    [
        ("PMID: 12345678", "pmid", "12345678"),
        ("12345678", "pmid", "12345678"),
        ("PMC1234567", "pmcid", "PMC1234567"),
        ("https://example.org/paper", "url", "https://example.org/paper"),
        ("https://doi.org/10.1000/example", "doi", "10.1000/example"),
        ("https://arxiv.org/abs/2401.12345v3", "arxiv", "2401.12345v3"),
    ],
)
def test_remote_source_variants_are_normalized_without_fetching(
    tmp_path: Path, input_value: str, kind: str, normalized: str
) -> None:
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(input_value, output)

    assert result.returncode == 0
    payload = result_json(result)
    assert payload["source"] == {
        "kind": kind,
        "value": normalized,
        "available": None,
    }
    assert any("not fetched" in warning for warning in payload["warnings"])


@pytest.mark.parametrize(
    ("suffix", "kind"),
    [
        (".md", "markdown"),
        (".markdown", "markdown"),
        (".txt", "text"),
        (".pptx", "pptx-template"),
    ],
)
def test_supported_local_file_types_are_recognized(
    tmp_path: Path, suffix: str, kind: str
) -> None:
    source = tmp_path / f"source{suffix}"
    source.write_bytes(b"source")
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(str(source), output)

    assert result.returncode == 0
    assert result_json(result)["source"] == {
        "kind": kind,
        "value": str(source.resolve()),
        "available": True,
    }


def test_existing_unsupported_local_file_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "paper.docx"
    source.write_bytes(b"source")
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(str(source), output)

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["source"]["kind"] == "unsupported"
    assert any("unsupported" in error for error in payload["errors"])


def test_missing_authoring_capability_is_an_error_without_site_packages(
    tmp_path: Path,
) -> None:
    source = tmp_path / "notes.txt"
    source.write_text("notes\n", encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()

    result = run_preflight(
        str(source), output, no_site_packages=True
    )

    assert result.returncode == 1
    payload = result_json(result)
    assert payload["capabilities"]["python_pptx"] is False
    assert any("python-pptx" in error for error in payload["errors"])


def test_invalid_cli_usage_returns_argparse_exit_two() -> None:
    result = subprocess.run(
        [sys.executable, str(PREFLIGHT)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert "usage:" in result.stderr


def test_human_output_is_available_without_json(tmp_path: Path) -> None:
    source = tmp_path / "notes.txt"
    source.write_text("notes\n", encoding="utf-8")
    output = tmp_path / "output"
    output.mkdir()

    result = subprocess.run(
        [
            sys.executable,
            str(PREFLIGHT),
            str(source),
            "--output",
            str(output),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert result.stderr == ""
    assert "Paper2PPT preflight: OK" in result.stdout


def test_skill_documents_the_deterministic_preflight_command() -> None:
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    routing = (ROOT / "references" / "tool-routing.md").read_text(encoding="utf-8")
    command = "python scripts/preflight.py INPUT --output PATH"

    assert command in skill
    assert command in routing
    assert "--create-output" in routing
    assert "--json" in routing
    assert "does not fetch" in routing.lower()
