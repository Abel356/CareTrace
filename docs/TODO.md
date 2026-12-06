# December 7, 2026

## Record one approval for an exact provisional packet

Use the explicitly selected local SQLite file and the tenant and assessment
from `draft-packet`. Accept the expected content SHA-256, a synthetic reviewer
UUID, and a reason through the offline CLI. Rebuild and validate the draft in
the approval transaction, compare the expected digest, and bind the approval
to the exact packet content. Save the approval and its tenant audit event
atomically with a UTC timestamp. Schedule rendered export separately.

Verify read-only reopening of the approval, exact digest and citation, and
rejection of mismatched digests, foreign tenants, and repeated approvals. Force
an audit write failure and verify rollback and safe retry.
