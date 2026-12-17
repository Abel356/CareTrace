# December 18, 2026

## Download approved Markdown from the local packet preview

Show a Markdown download link in the opt-in synthetic packet preview once a
matching approval is visible. Use a same-origin GET that forwards the tenant
and original assessment IDs to the local packet API so it can revalidate the
approval at download time. Preserve the attachment bytes and no-store policy.

Verify keyboard access, CLI byte parity, the absence of the link before
approval, refusal after evidence changes, API outage handling, and production
exclusion.
