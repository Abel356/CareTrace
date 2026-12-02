# December 3, 2026

## Assign the saved surveillance checklist item to a synthetic owner

Use the saved July 1 surveillance checklist draft in an explicitly selected,
migrated local SQLite file. Accept an explicit synthetic owner UUID and move
the item from `needed` to `in_progress` in one transaction. Preserve the item
ID, rationale, reviewed assessment link, and exact citation. Record who made
the assignment and when in the tenant audit stream.

Verify the owner, state, and next audit sequence after reopening SQLite. Reject
a missing draft, a repeated assignment, or a foreign tenant. Confirm rejected
assignments leave the original review, checklist item, and audit history intact.
