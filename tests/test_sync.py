"""Unit tests for idempotent SyncEngine."""

from pathlib import Path

from apple_notes_to_obsidian.models import AppleNote, SyncAction
from apple_notes_to_obsidian.sync import run_sync
from apple_notes_to_obsidian.vault import VaultWriter


def test_sync_creates_skips_updates_and_preserves_existing_files(tmp_path: Path):
    existing_unrelated = tmp_path / "Existing Obsidian Note.md"
    existing_unrelated.write_text("# Keep me\n", encoding="utf-8")

    notes_v1 = [
        AppleNote(
            id="id-1",
            title="Alpha",
            body_html="<p>Version 1</p>",
            folder_path=("Work",),
            modified_at="2026-01-01T10:00:00Z",
        ),
        AppleNote(
            id="id-locked",
            title="Locked",
            body_html="",
            folder_path=("Personal",),
            is_locked=True,
        ),
        AppleNote(
            id="id-deleted",
            title="Deleted",
            body_html="<p>Gone</p>",
            folder_path=("Recently Deleted",),
            is_deleted=True,
        ),
    ]

    writer = VaultWriter(tmp_path)
    report1 = run_sync(notes_v1, writer)

    assert report1.count(SyncAction.CREATE) == 1
    assert report1.count(SyncAction.SKIP_LOCKED) == 1
    assert report1.count(SyncAction.SKIP_DELETED) == 1
    assert existing_unrelated.exists()

    # Re-run with unchanged notes -> SKIP_UNCHANGED
    writer2 = VaultWriter(tmp_path)
    report2 = run_sync(notes_v1, writer2)
    assert report2.count(SyncAction.SKIP_UNCHANGED) == 1
    assert report2.count(SyncAction.CREATE) == 0

    # Re-run with modified Alpha -> UPDATE in place
    notes_v2 = [
        AppleNote(
            id="id-1",
            title="Alpha",
            body_html="<p>Version 2</p>",
            folder_path=("Work",),
            modified_at="2026-01-02T10:00:00Z",
        )
    ]
    writer3 = VaultWriter(tmp_path)
    report3 = run_sync(notes_v2, writer3)
    assert report3.count(SyncAction.UPDATE) == 1
    alpha_path = tmp_path / "Work" / "Alpha.md"
    assert "Version 2" in alpha_path.read_text(encoding="utf-8")
    assert existing_unrelated.exists()
