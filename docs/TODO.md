# December 1, 2026

## Record one synthetic coverage override with an audit event

Add a local CLI workflow that records a human review decision for the bundled
ambiguous surveillance example on July 1, 2025. Use an explicitly selected
local SQLite database and the existing tenant-scoped review and audit store.
Require a synthetic reviewer ID, revised coverage label, and reason. Preserve
the original provisional assessment, exact source and policy references, the
reviewed revision, and its audit event in one transaction.

Verify a durable readback showing the original and revised labels, reason,
reviewer, decision time, and audit sequence. Exercise a rejected duplicate,
invalid evidence, and another tenant's read attempt against SQLite. Check that
rejected decisions leave the original assessment and audit stream intact.
