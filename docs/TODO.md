# December 6, 2026

## Draft one inspection-readiness packet from the reviewed item

Use the tenant-scoped `reviewed` item in the explicitly selected local SQLite
file. Produce a provisional JSON packet draft through the offline CLI using
`PacketContent`. Include the reviewed checklist item, its scheduled review
date, and the exact historical source and citation. Show the draft's content
SHA-256 so a later approval can bind to those exact bytes. Reserve export for
a separate recorded approval.

Verify identical content and digest across read-only reopens, exact citation
matching, and rejection of foreign, unreviewed, or inconsistent checklist
records. Confirm drafting preserves the checklist and audit history.
