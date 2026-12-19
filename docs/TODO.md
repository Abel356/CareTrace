# December 20, 2026

## Run the approved packet download smoke check in GitHub Actions

Run `pnpm run smoke:packet-download` as a named step in the existing web and
API contract job after workspace setup. Use the job's pinned runtime and the
command's disposable synthetic data and loopback services.

Verify the step passes on the hosted Linux runner, retains diagnostics for a
failed check, and leaves the subsequent production build usable. Confirm both
existing CI jobs pass for the final commit.
