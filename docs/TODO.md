# December 4, 2026

## Submit the assigned surveillance checklist item for review

Use the saved `in_progress` item in the explicitly selected, migrated local
SQLite file. Have the assigned synthetic owner record one synthetic evidence
reference and move the item to `ready_for_review` in one transaction with a
tenant audit event. Keep the owner, reviewed assessment, and exact historical
citation on the item.

Verify the reference, state, actor, and audit sequence after a read-only reopen.
Reject foreign tenants, a different actor, missing evidence, and repeated
submissions. Verify that a failed audit write leaves the item and history intact.
