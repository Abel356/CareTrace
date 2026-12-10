# December 11, 2026

## Preview a prepared synthetic packet through the local API

Add an opt-in development and test GET route that opens a server-configured
synthetic demo SQLite file read-only. Use the tenant and original assessment
IDs printed by the setup command to retrieve the provisional packet, including
its exact citation and content digest. Keep the route unavailable in production
and accept the database path only from server configuration.

Verify the response matches `draft-packet` on a freshly prepared demo and
that the request preserves the SQLite file bytes. Cover disabled configuration,
foreign tenant or assessment IDs, and missing or invalid saved evidence.
Regenerate the TypeScript API contract in an isolated checkpoint.
