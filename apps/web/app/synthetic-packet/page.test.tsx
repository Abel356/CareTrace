// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import PacketPreview from "./page";

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("Page unavailable");
  },
}));

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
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
