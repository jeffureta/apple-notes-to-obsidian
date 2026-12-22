"""Unit tests for Obsidian VaultWriter."""

from pathlib import Path

from apple_notes_to_obsidian.models import ConvertedNote, ExtractedAttachment
from apple_notes_to_obsidian.vault import VaultWriter, sanitize_name


def test_sanitize_name_handles_invalid_chars_and_empty():
    assert sanitize_name("Work / Project: A\\B") == "Work - Project - A - B"
    assert sanitize_name("   ") == "Untitled Note"
    assert sanitize_name("..hidden..") == "hidden"


def test_resolve_path_disambiguates_duplicate_titles(tmp_path: Path):
    writer = VaultWriter(tmp_path)
    p1 = writer.resolve_target_path(("Work",), "Meeting Notes", note_id="id-1")
    p1.parent.mkdir(parents=True, exist_ok=True)
    p1.write_text('---\napple_notes_id: "id-1"\n---\n', encoding="utf-8")

    writer.refresh_index()
    p_same = writer.resolve_target_path(("Work",), "Meeting Notes", note_id="id-1")
    p_dup = writer.resolve_target_path(("Work",), "Meeting Notes", note_id="id-2")

    assert p_same == p1
    assert p_dup != p1
    assert p_dup.name == "Meeting Notes (2).md"


def test_write_note_and_attachment_and_dry_run(tmp_path: Path):
    converted = ConvertedNote(
        markdown='---\napple_notes_id: "id-9"\nmodified: "2026-02-01T00:00:00Z"\n---\n\nHello\n',
        frontmatter={"apple_notes_id": "id-9", "modified": "2026-02-01T00:00:00Z"},
        attachments=[
            ExtractedAttachment(
                filename="att-abc.png",
                mime_type="image/png",
                data=b"pngbytes",
                content_hash="abc",
            )
        ],
    )

    dry_writer = VaultWriter(tmp_path, dry_run=True)
    target = dry_writer.resolve_target_path(("Personal",), "Diary", note_id="id-9")
    dry_writer.write_note(target, converted)
    assert not target.exists()
    assert not (tmp_path / "attachments" / "att-abc.png").exists()

    writer = VaultWriter(tmp_path, dry_run=False)
    target = writer.resolve_target_path(("Personal",), "Diary", note_id="id-9")
    writer.write_note(target, converted)
    assert target.exists()
    assert "Hello" in target.read_text(encoding="utf-8")
    assert (tmp_path / "attachments" / "att-abc.png").read_bytes() == b"pngbytes"
