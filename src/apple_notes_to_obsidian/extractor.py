"""Apple Notes extractor using macOS JXA (osascript -l JavaScript)."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Iterator

from apple_notes_to_obsidian.models import AppleNote

CommandRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class ExtractionError(RuntimeError):
    """Raised when extracting notes from Apple Notes via osascript fails."""


_JXA_SCRIPT = r"""
function run(argv) {
  var accountFilter = (argv && argv.length > 0 && argv[0]) ? argv[0] : "";
  var Notes = Application("Notes");
  var results = [];

  function isRecentlyDeleted(name) {
    return name === "Recently Deleted";
  }

  function walkFolder(folder, pathParts, accountName) {
    var folderName = "";
    try { folderName = folder.name(); } catch (e) { folderName = "Untitled Folder"; }
    var currentPath = pathParts.concat([folderName]);
    var deleted = isRecentlyDeleted(folderName);

    var notes = [];
    try { notes = folder.notes(); } catch (e) { notes = []; }

    for (var i = 0; i < notes.length; i++) {
      var n = notes[i];
      var id = "";
      var title = "Untitled Note";
      var created = "";
      var modified = "";
      var locked = false;
      var body = "";

      try { id = n.id(); } catch (e) {}
      try { title = n.name() || "Untitled Note"; } catch (e) {}
      try { created = n.creationDate().toISOString(); } catch (e) {}
      try { modified = n.modificationDate().toISOString(); } catch (e) {}
      try { locked = !!n.passwordProtected(); } catch (e) { locked = false; }

      if (!locked && !deleted) {
        try { body = n.body() || ""; } catch (e) { body = ""; }
      }

      results.push({
        id: id,
        title: title,
        body_html: body,
        folder_path: currentPath,
        account: accountName,
        created_at: created,
        modified_at: modified,
        is_locked: locked,
        is_deleted: deleted
      });
    }

    var subfolders = [];
    try { subfolders = folder.folders(); } catch (e) { subfolders = []; }
    for (var j = 0; j < subfolders.length; j++) {
      walkFolder(subfolders[j], currentPath, accountName);
    }
  }

  var accounts = Notes.accounts();
  for (var a = 0; a < accounts.length; a++) {
    var acc = accounts[a];
    var accName = "";
    try { accName = acc.name(); } catch (e) { accName = "iCloud"; }
    if (accountFilter && accName !== accountFilter) continue;

    var topFolders = [];
    try { topFolders = acc.folders(); } catch (e) { topFolders = []; }
    for (var f = 0; f < topFolders.length; f++) {
      walkFolder(topFolders[f], [], accName);
    }
  }

  return JSON.stringify(results);
}
"""


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class AppleNotesExtractor:
    """Extracts notes from Apple Notes on macOS via JXA osascript."""

    def __init__(
        self,
        runner: CommandRunner | None = None,
        account: str | None = None,
    ) -> None:
        self._runner = runner or _default_runner
        self._account = account or ""

    def iter_notes(self) -> Iterator[AppleNote]:
        cmd = ["osascript", "-l", "JavaScript", "-e", _JXA_SCRIPT, self._account]
        proc = self._runner(cmd)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "osascript failed").strip()
            raise ExtractionError(f"Failed to extract Apple Notes: {detail}")

        raw_output = (proc.stdout or "").strip()
        if not raw_output:
            return

        try:
            items = json.loads(raw_output)
        except json.JSONDecodeError as exc:
            raise ExtractionError(f"Invalid JSON returned by osascript: {exc}") from exc

        for item in items:
            folder_path = tuple(str(p) for p in item.get("folder_path", []))
            yield AppleNote(
                id=str(item.get("id", "")),
                title=str(item.get("title", "Untitled Note")),
                body_html=str(item.get("body_html", "")),
                folder_path=folder_path,
                account=str(item.get("account", "iCloud")),
                created_at=str(item.get("created_at", "")),
                modified_at=str(item.get("modified_at", "")),
                is_locked=bool(item.get("is_locked", False)),
                is_deleted=bool(item.get("is_deleted", False)),
            )
