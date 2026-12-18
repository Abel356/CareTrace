// @vitest-environment jsdom
import type { components } from "@caretrace/contracts/api";
import { cleanup, render, screen } from "@testing-library/react";
import axe from "axe-core";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import snapshot from "../../../../corpus/ontario/220246/v29/manifest.json";
import PacketPreview from "./page";

const scope = {
  tenant_id: "28e1dc6e-4220-4b33-a60f-6c6175aacdd8",
  assessment_id: "f4d7a989-b6c0-4a54-9c50-188377ae4d2c",
};

const passage = snapshot.passages.find(
  ({ locator }) => locator === "s. 102 (2)",
)!;
const quote = passage.citation.quote.split("\n(b)")[0];
const digest = "bd".repeat(32);
const downloadLink = { name: "Download approved Markdown" };

function packetResponse(): components["schemas"]["SyntheticPacketDraft"] {
  return {
    status: "provisional",
    content_sha256: digest,
    content: {
      id: "synthetic-packet",
      tenant_id: scope.tenant_id,
      as_of: "2025-07-01",
      corpus_version: "ontario-ipac-v29",
      unresolved_items: [],
      created_at: "2025-07-02T00:00:00Z",
      checklist: [
        {
          id: "synthetic-item",
          tenant_id: scope.tenant_id,
          description:
            "Gather the surveillance protocol and implementation evidence.",
          rationale: "Review how the documented measures are implemented.",
          state: "reviewed",
          review: {
            reason: "Reviewed the bundled example.",
            reviewer_id: "synthetic-reviewer",
            reviewed_at: "2025-07-02T00:00:00Z",
          },
          source: {
            ...passage.citation,
            quote,
            end: passage.citation.start + Array.from(quote).length,
          },
        },
      ],
      sources: [
        {
          document: {
            ...snapshot.document,
            jurisdiction: "CA-ON",
            kind: "regulation",
          },
          version: snapshot.version,
          sections: [
            {
              id: passage.section_id,
              source_version_id: snapshot.version.id,
              citation_url: passage.citation_url,
              locator: passage.locator,
              text: `(2) ${passage.citation.quote}`,
            },
          ],
        },
      ],
    },
  };
}

function approvalResponse(
  draft: ReturnType<typeof packetResponse>,
): components["schemas"]["SyntheticPacketApprovalReceipt"] {
  const reviewer = "3425eccc-bb60-4fd9-af3a-eec584a410d2";
  const reviewedAt = "2025-07-03T12:34:56.789123Z";
  return {
    packet: {
      content: draft.content,
      approval: {
        id: "75c78dd7-b3ce-41ad-b080-0bbbdb8b6808",
        packet_sha256: draft.content_sha256,
        review: {
          reviewer_id: reviewer,
          reviewed_at: reviewedAt,
          reason: "Reviewed the example for export.",
        },
        review_protocol_version: "synthetic-v1",
      },
    },
    audit_event: {
      id: "962039a2-7cfe-45b3-a1e3-90f41d2ade80",
      tenant_id: scope.tenant_id,
      subject_id: draft.content.id,
      actor_id: reviewer,
      action: "export_approved",
      occurred_at: reviewedAt,
      sequence: 5,
    },
  };
}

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
  { tenant_id: scope.tenant_id },
  { ...scope, tenant_id: "invalid" },
  { ...scope, assessment_id: "{f4d7a989-b6c0-4a54-9c50-188377ae4d2c}" },
  { ...scope, tenant_id: [scope.tenant_id, scope.tenant_id] },
  { ...scope, assessment_id: [scope.assessment_id, scope.assessment_id] },
])("withholds requests for incomplete or malformed scope %j", async (query) => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  render(await PacketPreview({ searchParams: Promise.resolve(query) }));
  const status = screen.getByRole("status");
  expect(status.textContent).toBe("Enter both IDs in UUID format.");
  expect(status.closest("#packet-feedback")?.getAttribute("tabindex")).toBe(
    "-1",
  );
  expect(fetchMock).not.toHaveBeenCalled();
});

it("shows the provisional receipt with the exact linked quote and digest", async () => {
  const packet = packetResponse();
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(Response.json(packet))
    .mockResolvedValueOnce(
      Response.json({ error: { code: "http_404" } }, { status: 404 }),
    );
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("CARETRACE_API_ORIGIN", "http://localhost:8001/ignored");
  const { container } = render(
    await PacketPreview({
      searchParams: Promise.resolve({
        ...scope,
        tenant_id: scope.tenant_id.toUpperCase(),
      }),
    }),
  );

  expect(fetchMock).toHaveBeenCalledTimes(2);
  const [url, options] = fetchMock.mock.calls[0];
  expect(url.origin).toBe("http://localhost:8001");
  expect(url.pathname).toBe("/api/v1/synthetic/ipac/packet");
  expect(Object.fromEntries(url.searchParams)).toEqual(scope);
  expect(options.cache).toBe("no-store");
  expect(
    screen.getByRole("heading", { name: "Provisional packet" }),
  ).toBeTruthy();
  expect(screen.getByText(/Reviewed evidence item/)).toBeTruthy();
  expect(
    screen.getByText("No verified approval matches this packet."),
  ).toBeTruthy();
  expect(screen.queryByRole("link", downloadLink)).toBeNull();
  expect(
    screen.getByRole("heading", {
      name: packet.content.checklist[0].description,
    }),
  ).toBeTruthy();
  expect(screen.getByRole("blockquote").textContent).toBe(quote);
  expect(
    screen
      .getByRole("link", { name: /s\. 102 \(2\).*v29/ })
      .getAttribute("href"),
  ).toBe(passage.citation_url);
  expect(screen.getByText(digest).textContent).toBe(packet.content_sha256);
  const report = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(report.violations.map(({ id }) => id)).toEqual([]);
});

it("shows the matching approval and requests it for the displayed scope", async () => {
  const draft = packetResponse();
  const receipt = approvalResponse(draft);
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce(Response.json(draft))
    .mockResolvedValueOnce(Response.json(receipt));
  vi.stubGlobal("fetch", fetchMock);
  const { container } = render(
    await PacketPreview({ searchParams: Promise.resolve(scope) }),
  );

  const [url, options] = fetchMock.mock.calls[1];
  expect(url.pathname).toBe("/api/v1/synthetic/ipac/packet/approval");
  expect(Object.fromEntries(url.searchParams)).toEqual(scope);
  expect(options.cache).toBe("no-store");
  expect(screen.getByText("Approved packet digest (SHA-256)")).toBeTruthy();
  expect(screen.getByText(digest)).toBeTruthy();
  expect(
    screen.getByText(receipt.packet.approval.review.reviewer_id),
  ).toBeTruthy();
  expect(screen.getByRole("time").getAttribute("datetime")).toBe(
    receipt.audit_event.occurred_at,
  );
  expect(screen.getByText(receipt.audit_event.id)).toBeTruthy();
  expect(screen.getByText("(sequence 5)")).toBeTruthy();
  expect(screen.getByRole("link", downloadLink).getAttribute("href")).toBe(
    `/synthetic-packet/markdown?${new URLSearchParams(scope)}`,
  );
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(screen.getByRole("blockquote").textContent).toBe(quote);
  const report = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(report.violations.map(({ id }) => id)).toEqual([]);
});

it.each(["digest", "tenant", "content"] as const)(
  "withholds approval for mismatched packet %s while retaining the draft",
  async (field) => {
    const draft = packetResponse();
    const receipt = approvalResponse(structuredClone(draft));
    const invalidate = {
      digest: () => (receipt.packet.approval.packet_sha256 = "ce".repeat(32)),
      tenant: () => (receipt.packet.content.tenant_id = scope.assessment_id),
      content: () => (receipt.packet.content.checklist[0].rationale = "Edited"),
    };
    invalidate[field]();
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(Response.json(draft))
        .mockResolvedValueOnce(Response.json(receipt)),
    );
    render(await PacketPreview({ searchParams: Promise.resolve(scope) }));

    expect(
      screen.getByText("Approval receipt is unavailable. Try again."),
    ).toBeTruthy();
    expect(screen.queryByText("Approved packet digest (SHA-256)")).toBeNull();
    expect(screen.queryByRole("link", downloadLink)).toBeNull();
    expect(screen.queryByText(receipt.audit_event.id)).toBeNull();
    expect(screen.getByRole("blockquote").textContent).toBe(quote);
    expect(screen.getByText(digest)).toBeTruthy();
  },
);

it.each([
  { tenant_id: scope.assessment_id },
  { subject_id: scope.assessment_id },
  { actor_id: null },
  { action: "evidence_reviewed" },
  { occurred_at: "2025-07-03T12:34:56Z" },
  { sequence: 0 },
  { id: "" },
] satisfies Partial<components["schemas"]["AuditEvent"]>[])(
  "withholds approval when the audit event conflicts at %j",
  async (change) => {
    const draft = packetResponse();
    const receipt = approvalResponse(draft);
    Object.assign(receipt.audit_event, change);
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(Response.json(draft))
        .mockResolvedValueOnce(Response.json(receipt)),
    );
    render(await PacketPreview({ searchParams: Promise.resolve(scope) }));

    expect(
      screen.getByText("Approval receipt is unavailable. Try again."),
    ).toBeTruthy();
    expect(screen.queryByText("Reviewer ID")).toBeNull();
    expect(screen.getByRole("blockquote").textContent).toBe(quote);
  },
);

it("withholds approval when the packet and audit event both omit the subject ID", async () => {
  const draft = packetResponse();
  const receipt = approvalResponse(draft);
  Reflect.deleteProperty(draft.content, "id");
  Reflect.deleteProperty(receipt.audit_event, "subject_id");
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(Response.json(draft))
      .mockResolvedValueOnce(Response.json(receipt)),
  );
  render(await PacketPreview({ searchParams: Promise.resolve(scope) }));

  expect(
    screen.getByText("Approval receipt is unavailable. Try again."),
  ).toBeTruthy();
  expect(screen.queryByText("Approval audit event")).toBeNull();
});

it.each([
  [
    "a failed connection",
    () => Promise.reject(new Error("Connection refused")),
  ],
  ["a service error", () => new Response(null, { status: 503 })],
  ["an invalid response", () => new Response("unexpected response")],
] as const)(
  "keeps the preview readable after %s during approval lookup",
  async (_, respond) => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(Response.json(packetResponse()))
        .mockImplementationOnce(respond),
    );
    render(await PacketPreview({ searchParams: Promise.resolve(scope) }));

    expect(
      screen.getByText("Approval receipt is unavailable. Try again."),
    ).toBeTruthy();
    expect(screen.queryByText("Reviewer ID")).toBeNull();
    expect(screen.queryByRole("link", downloadLink)).toBeNull();
    expect(screen.getByRole("blockquote").textContent).toBe(quote);
    expect(screen.getByText(digest)).toBeTruthy();
  },
);

it("announces insufficient evidence when the API cannot verify the requested packet", async () => {
  const missing = Response.json(
    { error: { code: "http_404", message: "Not Found" }, request_id: "demo" },
    { status: 404 },
  );
  const fetchMock = vi.fn().mockResolvedValue(missing);
  vi.stubGlobal("fetch", fetchMock);
  const { container } = render(
    await PacketPreview({ searchParams: Promise.resolve(scope) }),
  );
  expect(screen.getByRole("status").textContent).toMatch(
    /Insufficient evidence/,
  );
  expect(screen.queryByRole("blockquote")).toBeNull();
  expect(screen.queryByRole("heading", { name: "Export approval" })).toBeNull();
  expect(fetchMock).toHaveBeenCalledTimes(1);
  const report = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(report.violations.map(({ id }) => id)).toEqual([]);
});

it.each([
  ["offline API", () => Promise.reject(new Error("Local connection refused"))],
  ["unavailable database", () => new Response(null, { status: 503 })],
  ["non-CareTrace 404", () => new Response("Not Found", { status: 404 })],
  ["invalid JSON", () => new Response("unexpected response")],
  ["unexpected receipt", () => Response.json({ status: "approved" })],
] as const)("shows unavailable for an %s", async (_, respond) => {
  vi.stubGlobal("fetch", vi.fn().mockImplementation(respond));
  const { container } = render(
    await PacketPreview({ searchParams: Promise.resolve(scope) }),
  );
  expect(screen.getByRole("status").textContent).toMatch(
    /preview is unavailable/,
  );
  expect(screen.queryByRole("blockquote")).toBeNull();
  expect(screen.queryByText(digest)).toBeNull();
  const report = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(report.violations.map(({ id }) => id)).toEqual([]);
});

it.each(["packet tenant", "item tenant", "review state", "digest"] as const)(
  "withholds the receipt when the API returns an invalid %s",
  async (field) => {
    const packet = packetResponse();
    const [item] = packet.content.checklist;
    const invalidate = {
      "packet tenant": () => (packet.content.tenant_id = scope.assessment_id),
      "item tenant": () => (item.tenant_id = scope.assessment_id),
      "review state": () => (item.state = "ready_for_review"),
      digest: () => (packet.content_sha256 = "bad-digest"),
    };
    invalidate[field]();
    const response = Response.json(packet);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    render(await PacketPreview({ searchParams: Promise.resolve(scope) }));
    expect(screen.getByRole("status").textContent).toMatch(
      /preview is unavailable/,
    );
    expect(screen.queryByRole("blockquote")).toBeNull();
    expect(screen.queryByText("Packet digest (SHA-256)")).toBeNull();
  },
);

it.each([
  "offset",
  "quote",
  "section",
  "version link",
  "effective interval",
] as const)(
  "withholds the receipt when the citation has an invalid %s",
  async (field) => {
    const packet = packetResponse();
    const [source] = packet.content.sources;
    const [section] = source.sections;
    const span = packet.content.checklist[0].source;
    const invalidate = {
      offset: () => {
        span.start += 1;
        span.end += 1;
      },
      quote: () => (span.quote = `X${span.quote.slice(1)}`),
      section: () => (span.section_id = "unknown-section"),
      "version link": () =>
        (section.citation_url = section.citation_url.replace("/v29", "/v28")),
      "effective interval": () => (packet.content.as_of = "2025-08-01"),
    };
    invalidate[field]();
    const response = Response.json(packet);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    render(await PacketPreview({ searchParams: Promise.resolve(scope) }));
    expect(screen.getByRole("status").textContent).toMatch(
      /preview is unavailable/,
    );
    expect(screen.queryByRole("blockquote")).toBeNull();
    expect(screen.queryByText("Packet digest (SHA-256)")).toBeNull();
  },
);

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
