# apple-notes-to-obsidian

A lightweight, zero-runtime-dependency **Python 3 CLI** that non-destructively copies and idempotently syncs **Apple Notes** on macOS into an **Obsidian** vault.

## Features
- **Official macOS API (JXA via `osascript`)**: Resilient across macOS updates with no Full Disk Access required.
- **Clean Obsidian Markdown**: Mirrors Apple Notes folders, generates YAML frontmatter (`title`, `created`, `modified`, `source`, `apple_notes_id`, `folder`, `tags`), converts headings, lists, checklists, tables, links, and code blocks.
- **Attachments**: Extracts embedded base64 media to `attachments/` with deterministic hash-based filenames and Obsidian `![[wikilinks]]`.
- **Idempotent Sync**: Matches notes by `apple_notes_id`—creates new notes, updates modified notes, skips unchanged notes, and never deletes existing Obsidian files.
- **Safe by Default**: Skips `Recently Deleted` and password-protected (locked) notes, logging them in the migration report. Supports `--dry-run`.

## Installation

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Usage

```bash
# Preview migration without writing any files
.venv/bin/apple-notes-to-obsidian --output ~/Documents/ObsidianVault --dry-run --verbose

# Run migration
.venv/bin/apple-notes-to-obsidian --output ~/Documents/ObsidianVault

# Optional flags
.venv/bin/apple-notes-to-obsidian \
  --output ~/Documents/ObsidianVault \
  --attachments-dir attachments \
  --account iCloud \
  --verbose
```

> **macOS Permission Note**: On first run, macOS may prompt you to allow Terminal (or your IDE) to control **Notes.app**.

## Development & Testing

```bash
.venv/bin/pytest
```

<!-- kat:coffee:start -->
### ☕ Buy Me a Coffee

- [Stripe](https://buy.stripe.com/fZu5kD4IrgmI6ss2Jt0Ba00)
- [PayPal](https://paypal.me/jeffureta)
<!-- kat:coffee:end -->
