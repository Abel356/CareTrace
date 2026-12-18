import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { GET } from "./route";

const scope = {
  tenant_id: "28e1dc6e-4220-4b33-a60f-6c6175aacdd8",
  assessment_id: "f4d7a989-b6c0-4a54-9c50-188377ae4d2c",
};
const query = new URLSearchParams(scope).toString();
const attachment = 'attachment; filename="approved-packet.md"';
const markdownType = "text/markdown; charset=utf-8";
const fetchMock = vi.fn();

function request(params = query) {
  return new Request(
    `http://localhost:3000/synthetic-packet/markdown?${params}`,
  );
}

beforeEach(() => {
  vi.stubEnv("NODE_ENV", "test");
  vi.stubEnv("CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW", "true");
  vi.stubEnv("CARETRACE_API_ORIGIN", "http://localhost:8001");
  vi.stubGlobal("fetch", fetchMock.mockReset());
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("fetches the current approval for the exact scope and preserves attachment bytes", async () => {
  const bytes = new TextEncoder().encode("\ufeff# Packet — l’équipe\r\n\n");
  fetchMock.mockResolvedValue(
    new Response(bytes, {
      headers: {
        "Content-Type": markdownType,
        "Content-Disposition": attachment,
        "Set-Cookie": "upstream=sample",
      },
    }),
  );
  const uppercaseTenant = query.replace(
    scope.tenant_id,
    scope.tenant_id.toUpperCase(),
  );
  const response = await GET(request(uppercaseTenant));

  expect(fetchMock).toHaveBeenCalledOnce();
  const [url, options] = fetchMock.mock.calls[0];
  expect(url.origin).toBe("http://localhost:8001");
  expect(url.pathname).toBe("/api/v1/synthetic/ipac/packet/markdown");
  expect(Object.fromEntries(url.searchParams)).toEqual(scope);
  expect(options).toMatchObject({ cache: "no-store", redirect: "error" });
  expect(response.status).toBe(200);
  expect(response.headers.get("content-type")).toBe(markdownType);
  expect(response.headers.get("content-disposition")).toBe(attachment);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(response.headers.has("set-cookie")).toBe(false);
  expect(await response.bytes()).toEqual(bytes);
});

it.each([
  "",
  `tenant_id=${scope.tenant_id}`,
  `tenant_id=invalid&assessment_id=${scope.assessment_id}`,
  `${query}&tenant_id=${scope.tenant_id}`,
  `${query}&assessment_id=${scope.assessment_id}`,
  `${query}&path=other.md`,
])("rejects invalid or ambiguous query scope: %s", async (params) => {
  const response = await GET(request(params));
  expect(response.status).toBe(422);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(response.headers.has("content-disposition")).toBe(false);
  expect(fetchMock).not.toHaveBeenCalled();
});

it("honors a fresh upstream refusal even after the same URL served a download", async () => {
  fetchMock
    .mockResolvedValueOnce(
      new Response("# Previously approved packet", {
        headers: {
          "Content-Type": markdownType,
          "Content-Disposition": attachment,
        },
      }),
    )
    .mockResolvedValueOnce(new Response("internal details", { status: 404 }));

  expect((await GET(request())).status).toBe(200);
  const refused = await GET(request());
  expect(refused.status).toBe(404);
  expect(refused.headers.has("content-disposition")).toBe(false);
  expect(refused.headers.get("cache-control")).toBe("no-store");
  expect(await refused.text()).toBe(
    "No verified approval matches this packet.",
  );
  expect(fetchMock).toHaveBeenCalledTimes(2);
});

it.each([
  ["connection failure", () => Promise.reject(new Error("internal details"))],
  ["unavailable API", () => new Response("internal details", { status: 503 })],
  ["unexpected response", () => Response.json({ message: "internal details" })],
  [
    "inline Markdown",
    () =>
      new Response("internal details", {
        headers: { "Content-Type": markdownType },
      }),
  ],
  [
    "interrupted attachment",
    () =>
      new Response(
        new ReadableStream({
          start(controller) {
            controller.error(new Error("internal details"));
          },
        }),
        {
          headers: {
            "Content-Type": markdownType,
            "Content-Disposition": attachment,
          },
        },
      ),
  ],
] as const)("reports %s without sending an attachment", async (_, respond) => {
  fetchMock.mockImplementation(respond);
  const response = await GET(request());
  expect(response.status).toBe(503);
  expect(response.headers.has("content-disposition")).toBe(false);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(await response.text()).toBe(
    "Packet download is unavailable. Try again.",
  );
});

it.each([
  ["development", undefined],
  ["test", "false"],
  ["production", "true"],
] as const)("disables the download in %s with flag %s", async (mode, flag) => {
  vi.stubEnv("NODE_ENV", mode);
  vi.stubEnv("CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW", flag);
  const response = await GET(request());
  expect(response.status).toBe(404);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(fetchMock).not.toHaveBeenCalled();
});
