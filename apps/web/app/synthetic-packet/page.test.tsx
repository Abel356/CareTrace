// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import axe from "axe-core";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import PacketPreview from "./page";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("Page unavailable");
  },
}));

beforeEach(() => {
  vi.stubEnv("NODE_ENV", "test");
  vi.stubEnv("CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW", "true");
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("starts with a labelled native GET form and no API request", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const { container } = render(
    await PacketPreview({ searchParams: Promise.resolve({}) }),
  );
  const tenant = screen.getByRole<HTMLInputElement>("textbox", {
    name: "Tenant ID",
  });
  const assessment = screen.getByRole<HTMLInputElement>("textbox", {
    name: "Original assessment ID",
  });
  const submit = screen.getByRole<HTMLButtonElement>("button", {
    name: "Preview packet",
  });
  expect(tenant.required && assessment.required).toBe(true);
  expect(tenant.form).toBe(assessment.form);
  expect(submit.form).toBe(tenant.form);
  expect(submit.form?.method).toBe("get");
  expect(submit.form?.getAttribute("action")).toBe(
    "/synthetic-packet#packet-feedback",
  );
  expect(screen.queryByRole("status")).toBeNull();
  expect(fetchMock).not.toHaveBeenCalled();
  const report = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(report.violations.map(({ id }) => id)).toEqual([]);
});

it.each([
  ["development", undefined],
  ["test", "false"],
  ["production", "true"],
] as const)(
  "refuses direct requests in %s with flag %s",
  async (mode, flag) => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    vi.stubEnv("NODE_ENV", mode);
    vi.stubEnv("CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW", flag);

    await expect(
      PacketPreview({ searchParams: Promise.resolve({}) }),
    ).rejects.toThrow("Page unavailable");
    expect(fetchMock).not.toHaveBeenCalled();
  },
);
