# December 5, 2026

## Record a review of the submitted surveillance evidence

Use the saved `ready_for_review` item in the explicitly selected, migrated local
SQLite file. Record a synthetic reviewer distinct from the evidence owner, a
reason, and the UTC review time. Move the item to `reviewed` and append a
tenant `evidence_reviewed` audit event in the same transaction. Preserve the
submitted reference, owner, reviewed assessment, and exact historical citation.

Verify the review record and audit sequence after a read-only reopen. Reject
foreign tenants, owner self-review, unsubmitted items, and repeat reviews.
Verify that a failed audit write leaves the submission and history intact.
