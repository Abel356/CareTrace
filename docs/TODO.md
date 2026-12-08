# December 9, 2026

## Verify a saved synthetic Markdown packet

Add an offline checklist command that takes a local Markdown file and uses the
saved tenant-scoped approval to regenerate the expected export in memory.
Report whether the file matches the approved export byte for byte, and use the
existing approval checks before reporting a match.

Verify a fresh matching export succeeds. Return a nonzero status for an edited
quote, a changed approval field, a missing file, or invalid approval evidence.
Confirm verification preserves the file and the SQLite database.
