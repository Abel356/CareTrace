# December 2, 2026

## Draft one checklist item from the saved synthetic review

Use the saved July 1, 2025 synthetic surveillance override to draft one
evidence checklist item in an explicitly selected migrated SQLite file. Ask for
the home's documented surveillance protocol and record the exact verified source
span, the reviewed assessment ID, and the rationale. Use the existing
tenant-scoped checklist store and start the item in the `needed` state.

Verify durable readback after reopening SQLite. Exercise a repeated draft, a
missing override, and a foreign tenant. Check that rejected drafts leave the
saved review and its audit sequence intact.
