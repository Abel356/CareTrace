# December 12, 2026

## Show the prepared synthetic packet in the local web workspace

Add an opt-in development and test page that accepts the tenant ID and
original assessment ID from `synthetic_demo`. Fetch the packet on the server
through the existing API origin and generated `GET /api/v1/synthetic/ipac/packet`
contract. Render the provisional status, reviewed checklist item, exact
source quote and version link, and packet digest.

Verify keyboard submission and accessible result states for a fresh demo,
an unmatched scope or unverifiable packet, and an unavailable API. Check that
the displayed quote and digest match `draft-packet` and that the page is
unavailable in production.
