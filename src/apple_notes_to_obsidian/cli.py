"""Command-line entry point for apple-notes-to-obsidian."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from apple_notes_to_obsidian.extractor import AppleNotesExtractor, ExtractionError
from apple_notes_to_obsidian.models import NoteSyncRecord, SyncAction
from apple_notes_to_obsidian.sync import run_sync
from apple_notes_to_obsidian.vault import VaultWriter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apple-notes-to-obsidian",
        description="Non-destructively copy and idempotently sync Apple Notes to an Obsidian vault.",
    )
    parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Path to the target Obsidian vault directory.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview actions without writing any files.",
    )
    parser.add_argument(
        "--attachments-dir",
        default="attachments",
        help="Subfolder inside the vault for extracted attachments (default: attachments).",
    )
    parser.add_argument(
        "--account",
        default=None,
        help="Optional Apple Notes account filter (e.g. iCloud).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print per-note migration actions.",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    extractor_factory: Callable[..., object] | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    vault_path = Path(args.output).expanduser()
    writer = VaultWriter(
        vault_path=vault_path,
        attachments_dir=args.attachments_dir,
        dry_run=args.dry_run,
    )
    factory = extractor_factory or AppleNotesExtractor
    extractor = factory(account=args.account)

    if args.dry_run:
        print("=== DRY RUN (no files will be written) ===")

    def _log(record: NoteSyncRecord) -> None:
        if args.verbose or record.action in (SyncAction.SKIP_LOCKED, SyncAction.ERROR):
            suffix = f" -> {record.target_path}" if record.target_path else ""
            if record.reason:
                suffix += f" ({record.reason})"
            print(f"[{record.action.value.upper()}] {record.title}{suffix}")

    try:
        report = run_sync(extractor.iter_notes(), writer, on_record=_log)
    except ExtractionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print("\n--- Migration Summary ---")
    for line in report.summary_lines():
        print(line)

    return 0 if report.count(SyncAction.ERROR) == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
