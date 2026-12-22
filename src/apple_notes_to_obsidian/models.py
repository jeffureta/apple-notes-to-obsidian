"""Domain models for Apple Notes to Obsidian migration."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


@dataclass(frozen=True)
class AppleNote:
    """Represents a single note extracted from Apple Notes."""

    id: str
    title: str
    body_html: str
    folder_path: tuple[str, ...] = ()
    account: str = "iCloud"
    created_at: str = ""
    modified_at: str = ""
    is_locked: bool = False
    is_deleted: bool = False


@dataclass(frozen=True)
class ExtractedAttachment:
    """Represents an embedded binary attachment extracted from a note body."""

    filename: str
    mime_type: str
    data: bytes
    content_hash: str


@dataclass(frozen=True)
class ConvertedNote:
    """Represents a note converted to Obsidian Markdown with frontmatter."""

    markdown: str
    frontmatter: dict[str, Any]
    attachments: list[ExtractedAttachment] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


class SyncAction(str, Enum):
    """Outcome action taken for a single note during migration."""

    CREATE = "create"
    UPDATE = "update"
    SKIP_UNCHANGED = "skip_unchanged"
    SKIP_LOCKED = "skip_locked"
    SKIP_DELETED = "skip_deleted"
    ERROR = "error"


@dataclass(frozen=True)
class NoteSyncRecord:
    """Audit record describing the action taken for one note."""

    action: SyncAction
    note_id: str
    title: str
    folder_path: tuple[str, ...] = ()
    target_path: str | None = None
    reason: str = ""


@dataclass
class MigrationReport:
    """Summary report across an entire migration run."""

    records: list[NoteSyncRecord] = field(default_factory=list)

    def add(self, record: NoteSyncRecord) -> None:
        self.records.append(record)

    def count(self, action: SyncAction) -> int:
        return sum(1 for r in self.records if r.action == action)

    def summary_lines(self) -> list[str]:
        return [
            f"Created:        {self.count(SyncAction.CREATE)}",
            f"Updated:        {self.count(SyncAction.UPDATE)}",
            f"Skipped (same): {self.count(SyncAction.SKIP_UNCHANGED)}",
            f"Skipped (lock): {self.count(SyncAction.SKIP_LOCKED)}",
            f"Skipped (del):  {self.count(SyncAction.SKIP_DELETED)}",
            f"Errors:         {self.count(SyncAction.ERROR)}",
            f"Total seen:     {len(self.records)}",
        ]
