from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_release_metadata_exists() -> None:
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == "0.1.0"
    assert "MIT License" in (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert (ROOT / "requirements-dev.txt").is_file()


def test_repository_has_no_generated_outputs_tracked_by_default() -> None:
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (".venv/", "__pycache__/", ".pytest_cache/", "output/"):
        assert pattern in ignore
