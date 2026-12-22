"""Obsidian vault writer with filename sanitization, duplicate disambiguation, and frontmatter indexing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from apple_notes_to_obsidian.models import ConvertedNote

_INVALID_CHARS_RE = re.compile(r'[/\\:*?"<>|\x00-\x1f]+')
_SPACES_RE = re.compile(r"\s+")
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)
_FM_ID_RE = re.compile(r'^apple_notes_id:\s*"?(.*?)"?\s*$', re.MULTILINE)
_FM_MOD_RE = re.compile(r'^modified:\s*"?(.*?)"?\s*$', re.MULTILINE)


@dataclass(frozen=True)
class IndexedNote:
    """Metadata of an existing Markdown note in the target Obsidian vault."""

    path: Path
    note_id: str
    modified_at: str


def sanitize_name(name: str, fallback: str = "Untitled Note", max_length: int = 120) -> str:
    """Sanitize a folder or note title for safe macOS and Obsidian filenames."""
    cleaned = _INVALID_CHARS_RE.sub(" - ", name or "")
    cleaned = _SPACES_RE.sub(" ", cleaned).strip().strip(".")
    cleaned = re.sub(r"(?:\s*-\s*){2,}", " - ", cleaned).strip(" -")
    if not cleaned:
        return fallback
    return cleaned[:max_length].rstrip(" .")


class VaultWriter:
    """Manages idempotent reads/writes to an Obsidian vault directory."""

    def __init__(
        self,
        vault_path: Path,
        attachments_dir: str = "attachments",
        dry_run: bool = False,
    ) -> None:
        self.vault_path = Path(vault_path).expanduser()
        self.attachments_dir = attachments_dir.strip("/") or "attachments"
        self.dry_run = dry_run
        self._index: dict[str, IndexedNote] = {}
        self.refresh_index()

    def refresh_index(self) -> None:
        """Scan existing Markdown files in the vault for apple_notes_id frontmatter."""
        self._index.clear()
        if not self.vault_path.exists():
            return
        for md_file in self.vault_path.rglob("*.md"):
            try:
                head = md_file.read_text(encoding="utf-8", errors="ignore")[:2048]
            except OSError:
                continue
            fm_match = _FRONTMATTER_RE.match(head)
            if not fm_match:
                continue
            fm_text = fm_match.group(1)
            id_match = _FM_ID_RE.search(fm_text)
            if not id_match:
                continue
            note_id = id_match.group(1).strip()
            mod_match = _FM_MOD_RE.search(fm_text)
            modified_at = mod_match.group(1).strip() if mod_match else ""
            if note_id:
                self._index[note_id] = IndexedNote(
                    path=md_file,
                    note_id=note_id,
                    modified_at=modified_at,
                )

    def get_indexed(self, note_id: str) -> IndexedNote | None:
        return self._index.get(note_id)

    def resolve_target_path(
        self,
        folder_path: tuple[str, ...],
        title: str,
        note_id: str,
    ) -> Path:
        """Return existing path for note_id or a collision-free path under folder_path."""
        existing = self._index.get(note_id)
        if existing is not None:
            return existing.path

        safe_parts = [sanitize_name(part, fallback="Folder") for part in folder_path if part]
        target_dir = self.vault_path.joinpath(*safe_parts) if safe_parts else self.vault_path
        base_name = sanitize_name(title, fallback="Untitled Note")

        candidate = target_dir / f"{base_name}.md"
        counter = 2
        taken_paths = {entry.path for entry in self._index.values()}
        while candidate.exists() or candidate in taken_paths:
            candidate = target_dir / f"{base_name} ({counter}).md"
            counter += 1
        return candidate

    def write_note(self, target_path: Path, converted: ConvertedNote) -> None:
        """Write Markdown note and its extracted attachments (no-op in dry-run mode)."""
        note_id = str(converted.frontmatter.get("apple_notes_id", ""))
        modified_at = str(converted.frontmatter.get("modified", ""))

        if not self.dry_run:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(converted.markdown, encoding="utf-8")

            if converted.attachments:
                att_dir = self.vault_path / self.attachments_dir
                att_dir.mkdir(parents=True, exist_ok=True)
                for att in converted.attachments:
                    att_path = att_dir / att.filename
                    if not att_path.exists():
                        att_path.write_bytes(att.data)

        if note_id:
            self._index[note_id] = IndexedNote(
                path=target_path,
                note_id=note_id,
                modified_at=modified_at,
            )
