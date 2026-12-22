"""Unit tests for HTML-to-Obsidian Markdown converter."""

import base64

from apple_notes_to_obsidian.converter import convert_note
from apple_notes_to_obsidian.models import AppleNote


def _make_note(body_html: str, **overrides) -> AppleNote:
    defaults = dict(
        id="x-coredata://abc-123",
        title="Sample Note",
        body_html=body_html,
        folder_path=("Work", "Projects"),
        account="iCloud",
        created_at="2026-01-15T10:30:00Z",
        modified_at="2026-02-01T14:22:00Z",
    )
    defaults.update(overrides)
    return AppleNote(**defaults)


def test_frontmatter_and_basic_formatting():
    html = (
        "<h1>Project Plan</h1>"
        "<p>This is <b>bold</b>, <i>italic</i>, and <s>strike</s>.</p>"
        '<p>Visit <a href="https://example.com">Example</a>.</p>'
    )
    result = convert_note(_make_note(html))

    assert result.markdown.startswith("---\n")
    assert 'title: "Sample Note"' in result.markdown
    assert 'apple_notes_id: "x-coredata://abc-123"' in result.markdown
    assert 'folder: "Work/Projects"' in result.markdown
    assert 'source: "apple-notes"' in result.markdown
    assert "# Project Plan" in result.markdown
    assert "**bold**" in result.markdown
    assert "*italic*" in result.markdown
    assert "~~strike~~" in result.markdown
    assert "[Example](https://example.com)" in result.markdown


def test_lists_and_checklists():
    html = (
        "<ul>"
        "<li>Item one</li>"
        "<li>Item two</li>"
        "</ul>"
        "<ol>"
        "<li>First</li>"
        "<li>Second</li>"
        "</ol>"
        '<ul class="checklist">'
        '<li><input type="checkbox" checked> Done task</li>'
        '<li><input type="checkbox"> Open task</li>'
        "</ul>"
    )
    result = convert_note(_make_note(html))

    assert "- Item one" in result.markdown
    assert "- Item two" in result.markdown
    assert "1. First" in result.markdown
    assert "2. Second" in result.markdown
    assert "- [x] Done task" in result.markdown
    assert "- [ ] Open task" in result.markdown


def test_base64_image_extraction_to_wikilink():
    raw = b"\x89PNG\r\n\x1a\nfakeimage"
    b64 = base64.b64encode(raw).decode("ascii")
    html = f'<p>Look:<br><img src="data:image/png;base64,{b64}" alt="diagram"></p>'

    result = convert_note(_make_note(html), attachments_dir="attachments")

    assert len(result.attachments) == 1
    att = result.attachments[0]
    assert att.mime_type == "image/png"
    assert att.data == raw
    assert att.filename.endswith(".png")
    assert f"![[attachments/{att.filename}]]" in result.markdown


def test_table_conversion_to_gfm():
    html = (
        "<table>"
        "<tr><th>Name</th><th>Role</th></tr>"
        "<tr><td>Alice</td><td>Dev</td></tr>"
        "<tr><td>Bob</td><td>QA</td></tr>"
        "</table>"
    )
    result = convert_note(_make_note(html))

    assert "| Name | Role |" in result.markdown
    assert "| --- | --- |" in result.markdown
    assert "| Alice | Dev |" in result.markdown
    assert "| Bob | QA |" in result.markdown


def test_hashtag_extraction_into_frontmatter_tags():
    html = "<p>Notes about #obsidian and #Knowledge_Base! Not #123.</p>"
    result = convert_note(_make_note(html))

    assert "obsidian" in result.tags
    assert "knowledge_base" in result.tags
    assert "123" not in result.tags
    assert "tags:" in result.markdown
    assert "  - obsidian" in result.markdown
    assert "  - knowledge_base" in result.markdown
