# November 30, 2026

## Display the synthetic surveillance comparison in the local web UI

Add an opt-in development and test panel that calls the coverage API through
the existing server-side API origin and generated contract. Let the reviewer
select one bundled example and one review date. Show the provisional coverage
label, exact source quote and historical link, searched policy passages, and
any supporting excerpt. Render insufficient-evidence and unavailable states
and exclude the panel from production.

Verify all four labels and both revision links with component tests and live
loopback requests. Cover an uncovered date, API unavailability, keyboard
navigation, and production exclusion. Run the web checks and contract drift
detection.
