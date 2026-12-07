# December 8, 2026

## Render one approved synthetic packet as Markdown

Add an offline checklist command that opens the selected SQLite database
read-only and resolves the tenant and assessment through the validated saved
packet approval. Render deterministic UTF-8 Markdown with a provisional
inspection-preparation label, the packet digest, approver and UTC approval
time, the reviewed checklist and evidence reference, and the exact historical
quote, offsets, link, version, and source provenance.

Verify identical output across separate CLI processes and an unchanged SQLite
file. Reject an unapproved packet, a foreign tenant, and an approval whose
content or audit evidence fails verification before emitting Markdown.
