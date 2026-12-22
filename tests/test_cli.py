"""Unit tests for the CLI interface."""

from pathlib import Path

from apple_notes_to_obsidian.cli import main
from apple_notes_to_obsidian.models import AppleNote


class _FakeExtractor:
    def __init__(self, account=None):
        self.account = account

    def iter_notes(self):
        yield AppleNote(
            id="cli-1",
            title="CLI Test",
            body_html="<p>Hello CLI</p>",
            folder_path=("Notes",),
            modified_at="2026-02-01T00:00:00Z",
        )


def test_cli_dry_run_prints_summary_and_does_not_write(tmp_path: Path, capsys):
    exit_code = main(
        ["--output", str(tmp_path), "--dry-run", "--verbose"],
        extractor_factory=_FakeExtractor,
    )
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "DRY RUN" in out
    assert "Created:        1" in out
    assert not (tmp_path / "Notes" / "CLI Test.md").exists()
