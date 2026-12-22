"""Convert Apple Notes HTML bodies into clean Obsidian Markdown with YAML frontmatter."""

from __future__ import annotations

import base64
import hashlib
import mimetypes
import re
from html.parser import HTMLParser
from typing import Any

from apple_notes_to_obsidian.models import AppleNote, ConvertedNote, ExtractedAttachment

_DATA_URI_RE = re.compile(
    r"^data:(?P<mime>[a-zA-Z0-9.+_-]+/[a-zA-Z0-9.+_-]+);base64,(?P<data>.+)$",
    re.DOTALL,
)
_HASHTAG_RE = re.compile(r"(?<![\w&/])#([A-Za-z][A-Za-z0-9_/-]*)")

_MIME_EXT_OVERRIDES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/svg+xml": ".svg",
    "application/pdf": ".pdf",
}


def _yaml_escape(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _format_frontmatter(data: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in data.items():
        if isinstance(value, list):
            if not value:
                lines.append(f"{key}: []")
            else:
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {item}")
        else:
            lines.append(f"{key}: {_yaml_escape(str(value))}")
    lines.append("---")
    return "\n".join(lines)


def _extract_tags(text: str) -> list[str]:
    seen: dict[str, None] = {}
    for match in _HASHTAG_RE.finditer(text):
        tag = match.group(1).lower()
        seen.setdefault(tag, None)
    return list(seen.keys())


def _ext_for_mime(mime_type: str) -> str:
    if mime_type in _MIME_EXT_OVERRIDES:
        return _MIME_EXT_OVERRIDES[mime_type]
    guessed = mimetypes.guess_extension(mime_type)
    return guessed or ".bin"


class _NotesHTMLToMarkdown(HTMLParser):
    """Streaming HTMLParser converting Apple Notes HTML to Obsidian Markdown."""

    def __init__(self, attachments_dir: str = "attachments") -> None:
        super().__init__(convert_charrefs=True)
        self.attachments_dir = attachments_dir.strip("/")
        self.attachments: list[ExtractedAttachment] = []
        self._parts: list[str] = []
        self._list_stack: list[dict[str, Any]] = []
        self._link_href: str | None = None
        self._link_text: list[str] = []
        self._in_pre = False
        self._in_code = False
        self._in_blockquote = False
        self._in_table = False
        self._table_rows: list[list[str]] = []
        self._current_row: list[str] = []
        self._current_cell: list[str] | None = None
        self._li_has_checkbox = False

    def _emit(self, text: str) -> None:
        if self._current_cell is not None:
            self._current_cell.append(text)
        elif self._link_href is not None:
            self._link_text.append(text)
        else:
            self._parts.append(text)

    def _ensure_newline(self) -> None:
        if not self._parts:
            return
        if not self._parts[-1].endswith("\n"):
            self._parts.append("\n")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()

        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag[1])
            self._ensure_newline()
            self._emit("#" * level + " ")
        elif tag in ("p", "div"):
            self._ensure_newline()
        elif tag == "br":
            self._emit("\n")
        elif tag in ("b", "strong"):
            self._emit("**")
        elif tag in ("i", "em"):
            self._emit("*")
        elif tag in ("s", "strike", "del"):
            self._emit("~~")
        elif tag == "u":
            self._emit("<u>")
        elif tag == "pre":
            self._in_pre = True
            self._ensure_newline()
            self._emit("```\n")
        elif tag == "code":
            if not self._in_pre:
                self._in_code = True
                self._emit("`")
        elif tag == "blockquote":
            self._in_blockquote = True
            self._ensure_newline()
            self._emit("> ")
        elif tag == "a":
            self._link_href = attr_map.get("href", "")
            self._link_text = []
        elif tag == "ul":
            self._list_stack.append({"type": "ul", "index": 0})
            self._ensure_newline()
        elif tag == "ol":
            self._list_stack.append({"type": "ol", "index": 0})
            self._ensure_newline()
        elif tag == "li":
            self._li_has_checkbox = False
            self._ensure_newline()
            if self._list_stack:
                current = self._list_stack[-1]
                indent = "  " * (len(self._list_stack) - 1)
                if current["type"] == "ol":
                    current["index"] += 1
                    self._emit(f"{indent}{current['index']}. ")
                else:
                    self._emit(f"{indent}- ")
            else:
                self._emit("- ")
        elif tag == "input" and attr_map.get("type", "").lower() == "checkbox":
            self._li_has_checkbox = True
            checked = "checked" in attr_map
            # Replace trailing "- " emitted by <li> if present
            if self._parts and self._parts[-1].endswith("- "):
                self._parts[-1] = self._parts[-1][:-2]
            marker = "- [x]" if checked else "- [ ]"
            self._emit(marker)
        elif tag == "img":
            self._handle_img(attr_map.get("src", ""), attr_map.get("alt", ""))
        elif tag == "table":
            self._in_table = True
            self._table_rows = []
            self._ensure_newline()
        elif tag == "tr" and self._in_table:
            self._current_row = []
        elif tag in ("th", "td") and self._in_table:
            self._current_cell = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "div"):
            self._emit("\n\n")
        elif tag in ("b", "strong"):
            self._emit("**")
        elif tag in ("i", "em"):
            self._emit("*")
        elif tag in ("s", "strike", "del"):
            self._emit("~~")
        elif tag == "u":
            self._emit("</u>")
        elif tag == "pre":
            self._in_pre = False
            self._ensure_newline()
            self._emit("```\n\n")
        elif tag == "code":
            if not self._in_pre and self._in_code:
                self._in_code = False
                self._emit("`")
        elif tag == "blockquote":
            self._in_blockquote = False
            self._emit("\n\n")
        elif tag == "a":
            label = "".join(self._link_text).strip()
            href = self._link_href or ""
            self._link_href = None
            self._link_text = []
            if href:
                self._emit(f"[{label or href}]({href})")
            elif label:
                self._emit(label)
        elif tag in ("ul", "ol"):
            if self._list_stack:
                self._list_stack.pop()
            if not self._list_stack:
                self._emit("\n")
        elif tag == "li":
            self._li_has_checkbox = False
            self._emit("\n")
        elif tag in ("th", "td") and self._in_table and self._current_cell is not None:
            cell_text = "".join(self._current_cell).strip().replace("\n", " ")
            self._current_row.append(cell_text)
            self._current_cell = None
        elif tag == "tr" and self._in_table:
            if self._current_row:
                self._table_rows.append(self._current_row)
            self._current_row = []
        elif tag == "table" and self._in_table:
            self._in_table = False
            self._emit_table()

    def handle_data(self, data: str) -> None:
        if self._li_has_checkbox and data.startswith(" "):
            self._emit(data)
            self._li_has_checkbox = False
            return
        self._emit(data)

    def _handle_img(self, src: str, alt: str) -> None:
        match = _DATA_URI_RE.match(src.strip())
        if match:
            mime_type = match.group("mime").lower()
            raw_b64 = match.group("data").strip()
            try:
                data = base64.b64decode(raw_b64)
            except Exception:
                self._emit(f"![{alt}]({src})")
                return
            digest = hashlib.sha256(data).hexdigest()[:12]
            ext = _ext_for_mime(mime_type)
            filename = f"att-{digest}{ext}"
            self.attachments.append(
                ExtractedAttachment(
                    filename=filename,
                    mime_type=mime_type,
                    data=data,
                    content_hash=digest,
                )
            )
            self._emit(f"![[{self.attachments_dir}/{filename}]]")
        elif src:
            self._emit(f"![{alt}]({src})")

    def _emit_table(self) -> None:
        if not self._table_rows:
            return
        col_count = max(len(row) for row in self._table_rows)
        normalized = [row + [""] * (col_count - len(row)) for row in self._table_rows]
        header = normalized[0]
        self._parts.append("| " + " | ".join(header) + " |\n")
        self._parts.append("| " + " | ".join(["---"] * col_count) + " |\n")
        for row in normalized[1:]:
            self._parts.append("| " + " | ".join(row) + " |\n")
        self._parts.append("\n")
        self._table_rows = []

    def get_markdown(self) -> str:
        raw = "".join(self._parts)
        cleaned = re.sub(r"\n{3,}", "\n\n", raw).strip()
        return cleaned


def convert_note(note: AppleNote, attachments_dir: str = "attachments") -> ConvertedNote:
    """Convert an AppleNote into a ConvertedNote with Obsidian Markdown & frontmatter."""
    parser = _NotesHTMLToMarkdown(attachments_dir=attachments_dir)
    parser.feed(note.body_html or "")
    parser.close()

    body_md = parser.get_markdown()
    tags = _extract_tags(body_md)

    frontmatter: dict[str, Any] = {
        "title": note.title or "Untitled Note",
        "created": note.created_at,
        "modified": note.modified_at,
        "source": "apple-notes",
        "apple_notes_id": note.id,
        "folder": "/".join(note.folder_path),
        "tags": tags,
    }

    fm_block = _format_frontmatter(frontmatter)
    full_md = f"{fm_block}\n\n{body_md}\n" if body_md else f"{fm_block}\n"

    return ConvertedNote(
        markdown=full_md,
        frontmatter=frontmatter,
        attachments=parser.attachments,
        tags=tags,
    )
