# November 29, 2026

## Expose the synthetic surveillance comparison through a local API

Add an opt-in, read-only development and test route for the offline
surveillance comparison. Accept a review date and one of the four bundled
example names. Reuse the existing comparison and return the same provisional
assessment, exact source and policy citations, or `insufficient_evidence`.
Keep the route disabled in production and limit input to the date and example.

Verify CLI and HTTP results agree for all four examples across the June 30 to
July 1 revision boundary. Test uncovered dates, invalid input, and the opt-in
and production gates. Regenerate the TypeScript contract in an isolated
commit, then run API tests and contract drift detection.
