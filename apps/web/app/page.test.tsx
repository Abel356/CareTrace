// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import axe from "axe-core";
import { afterEach, expect, it, vi } from "vitest";
import Home from "./page";
import { StatusCard } from "./service-status";

vi.mock("./service-status", async (importOriginal) => {
  const original = await importOriginal<typeof import("./service-status")>();
  return {
    ...original,
    ServiceStatus: () => <original.StatusCard state="ready" />,
  };
});

vi.mock("./synthetic-coverage-panel", () => ({
  SyntheticCoveragePanel: () => (
    <h2>Synthetic surveillance policy comparison</h2>
  ),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

it("renders accessibility landmarks, source abstention, and review guidance", async () => {
  vi.stubEnv("CARETRACE_ENABLE_PUBLIC_IPAC", "false");
  const { container } = render(<Home searchParams={Promise.resolve({})} />);
  expect(screen.getByRole("navigation", { name: "Workspace" })).toBeTruthy();
  expect(screen.getByRole("main")).toBeTruthy();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "IPAC inspection readiness",
  );
  expect(screen.getByText("Insufficient evidence")).toBeTruthy();
  expect(screen.getByText(/qualified legal advice/)).toBeTruthy();
  expect(screen.getByText("Available")).toBeTruthy();
  const report = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(report.violations.map((violation) => violation.id)).toEqual([]);
});

it.each([
  ["development", undefined, false],
  ["development", "true", true],
  ["test", "true", true],
  ["production", "true", false],
] as const)(
  "gates policy comparison in %s with the flag set to %s",
  (environment, enabled, visible) => {
    vi.stubEnv("NODE_ENV", environment);
    vi.stubEnv("CARETRACE_ENABLE_SYNTHETIC_COVERAGE", enabled);
    render(
      <Home
        searchParams={Promise.resolve({
          coverage_example: "direct",
          coverage_as_of: "2025-07-01",
        })}
      />,
    );

    const link = screen.queryByRole("link", { name: "Policy comparison" });
    const heading = screen.queryByRole("heading", {
      name: "Synthetic surveillance policy comparison",
    });
    expect(Boolean(link)).toBe(visible);
    expect(Boolean(heading)).toBe(visible);
    if (visible) expect(link?.getAttribute("href")).toBe("#synthetic-coverage");
  },
);

it.each([
  ["development", undefined, null],
  ["development", "true", "/synthetic-packet"],
  ["test", "true", "/synthetic-packet"],
  ["production", "true", null],
] as const)(
  "gates packet navigation in %s with flag %s",
  (mode, flag, href) => {
    vi.stubEnv("NODE_ENV", mode);
    vi.stubEnv("CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW", flag);
    render(<Home searchParams={Promise.resolve({})} />);
    const link = screen.queryByRole("link", { name: "Packet preview" });
    expect(link?.getAttribute("href") ?? null).toBe(href);
  },
);

it.each([
  ["development", "false"],
  ["production", "true"],
] as const)(
  "hides citation lookup in %s with the flag set to %s",
  (environment, enabled) => {
    vi.stubEnv("NODE_ENV", environment);
    vi.stubEnv("CARETRACE_ENABLE_PUBLIC_IPAC", enabled);
    render(
      <Home
        searchParams={Promise.resolve({ q: "protocols", as_of: "2025-06-27" })}
      />,
    );
    expect(screen.queryByRole("link", { name: "Citation lookup" })).toBeNull();
    expect(
      screen.queryByRole("heading", { name: "Public IPAC citation lookup" }),
    ).toBeNull();
  },
);

it.each([
  ["checking", "Checking"],
  ["unavailable", "Unavailable"],
] as const)("announces the %s state", (state, label) => {
  render(<StatusCard state={state} />);
  expect(screen.getByRole("status").textContent).toContain(label);
});
