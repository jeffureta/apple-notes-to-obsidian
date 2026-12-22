"""Idempotent sync engine orchestrating extraction, conversion, and vault writing."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from apple_notes_to_obsidian.converter import convert_note
from apple_notes_to_obsidian.models import (
    AppleNote,
    MigrationReport,
    NoteSyncRecord,
    SyncAction,
)
from apple_notes_to_obsidian.vault import VaultWriter


def run_sync(
    notes: Iterable[AppleNote],
    writer: VaultWriter,
    on_record: Callable[[NoteSyncRecord], None] | None = None,
) -> MigrationReport:
    """Sync Apple Notes into an Obsidian vault non-destructively and idempotently."""
    report = MigrationReport()

    def _emit(record: NoteSyncRecord) -> None:
        report.add(record)
        if on_record is not None:
            on_record(record)

    for note in notes:
        if note.is_deleted or "Recently Deleted" in note.folder_path:
            _emit(
                NoteSyncRecord(
                    action=SyncAction.SKIP_DELETED,
                    note_id=note.id,
                    title=note.title,
                    folder_path=note.folder_path,
                    reason="In Recently Deleted",
                )
            )
            continue

        if note.is_locked:
            _emit(
                NoteSyncRecord(
                    action=SyncAction.SKIP_LOCKED,
                    note_id=note.id,
                    title=note.title,
                    folder_path=note.folder_path,
                    reason="Password protected / locked",
                )
            )
            continue

        try:
            existing = writer.get_indexed(note.id)
            if existing is not None and existing.modified_at == note.modified_at and note.modified_at:
                _emit(
                    NoteSyncRecord(
                        action=SyncAction.SKIP_UNCHANGED,
                        note_id=note.id,
                        title=note.title,
                        folder_path=note.folder_path,
                        target_path=str(existing.path),
                    )
                )
                continue

            action = SyncAction.UPDATE if existing is not None else SyncAction.CREATE
            target_path = writer.resolve_target_path(note.folder_path, note.title, note.id)
            converted = convert_note(note, attachments_dir=writer.attachments_dir)
            writer.write_note(target_path, converted)

            _emit(
                NoteSyncRecord(
                    action=action,
                    note_id=note.id,
                    title=note.title,
                    folder_path=note.folder_path,
                    target_path=str(target_path),
                )
            )
        except Exception as exc:
            _emit(
                NoteSyncRecord(
                    action=SyncAction.ERROR,
                    note_id=note.id,
                    title=note.title,
                    folder_path=note.folder_path,
                    reason=str(exc),
                )
            )

    return report
