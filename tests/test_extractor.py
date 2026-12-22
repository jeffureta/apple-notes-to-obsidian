"""Unit tests for Apple Notes JXA extractor."""

import json
import subprocess

import pytest

from apple_notes_to_obsidian.extractor import AppleNotesExtractor, ExtractionError


def _fake_runner(payload: dict | list):
    def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=0,
            stdout=json.dumps(payload),
            stderr="",
        )

    return run


def test_iter_notes_parses_jxa_json_payload():
    sample = [
        {
            "id": "x-coredata://1",
            "title": "Idea",
            "body_html": "<div>Hello</div>",
            "folder_path": ["Work", "Ideas"],
            "account": "iCloud",
            "created_at": "2026-01-01T00:00:00.000Z",
            "modified_at": "2026-01-02T00:00:00.000Z",
            "is_locked": False,
            "is_deleted": False,
        },
        {
            "id": "x-coredata://2",
            "title": "Secret",
            "body_html": "",
            "folder_path": ["Personal"],
            "account": "iCloud",
            "created_at": "2026-01-01T00:00:00.000Z",
            "modified_at": "2026-01-01T00:00:00.000Z",
            "is_locked": True,
            "is_deleted": False,
        },
    ]

    extractor = AppleNotesExtractor(runner=_fake_runner(sample))
    notes = list(extractor.iter_notes())

    assert len(notes) == 2
    assert notes[0].title == "Idea"
    assert notes[0].folder_path == ("Work", "Ideas")
    assert notes[1].is_locked is True


def test_iter_notes_raises_extraction_error_on_osascript_failure():
    def failing_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=1,
            stdout="",
            stderr="execution error: Not authorized to send Apple events to Notes.",
        )

    extractor = AppleNotesExtractor(runner=failing_runner)
    with pytest.raises(ExtractionError, match="Not authorized"):
        list(extractor.iter_notes())
