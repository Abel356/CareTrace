// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import axe from "axe-core";
import { afterEach, expect, it, vi } from "vitest";
import v28 from "../../../corpus/ontario/220246/v28/manifest.json";
import v29 from "../../../corpus/ontario/220246/v29/manifest.json";
import { SyntheticCoveragePanel } from "./synthetic-coverage-panel";

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("starts with labelled native controls and no assessment request", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  const { container } = render(
    await SyntheticCoveragePanel({ searchParams: Promise.resolve({}) }),
  );
  const example = screen.getByRole<HTMLSelectElement>("combobox", {
    name: "Policy example",
  });
  const date = screen.getByLabelText<HTMLInputElement>("Review date");
  const submit = screen.getByRole<HTMLButtonElement>("button", {
    name: "Compare policy",
  });
  expect(example.required && date.required).toBe(true);
  expect(date.type).toBe("date");
  expect([...example.options].map(({ value }) => value)).toEqual([
    "",
    "direct",
    "partial",
    "unrelated",
    "ambiguous",
  ]);
  expect(example.form).toBe(date.form);
  expect(example.form).toBe(submit.form);
  expect(submit.form?.getAttribute("action")).toBe("/#synthetic-coverage");
  expect(submit.form?.method).toBe("get");
  expect(fetchMock).not.toHaveBeenCalled();
  expect(screen.queryByRole("status")).toBeNull();
  const result = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
  });
  expect(result.violations.map(({ id }) => id)).toEqual([]);
});

it.each([
  { coverage_example: "direct" },
  { coverage_example: "constructor", coverage_as_of: "2025-07-01" },
  { coverage_example: ["direct", "direct"], coverage_as_of: "2025-07-01" },
  { coverage_example: "direct", coverage_as_of: ["2025-07-01", "2025-07-01"] },
  { coverage_example: "direct", coverage_as_of: "2025-02-29" },
  { coverage_example: "direct", coverage_as_of: "0000-07-01" },
  { coverage_example: "direct", coverage_as_of: "2025-7-1" },
])("blocks incomplete, repeated, or invalid form input %j", async (query) => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  render(
    await SyntheticCoveragePanel({ searchParams: Promise.resolve(query) }),
  );
  expect(screen.getByRole("status").textContent).toMatch(
    /Choose a bundled policy example/,
  );
  expect(fetchMock).not.toHaveBeenCalled();
});

it.each([
  [
    "uncovered date",
    () => Response.json({ status: "insufficient_evidence" }),
    /Insufficient evidence/,
  ],
  [
    "disabled endpoint",
    () => new Response(null, { status: 404 }),
    /Policy comparison is unavailable/,
  ],
  [
    "non-JSON response",
    () => new Response("unavailable"),
    /Policy comparison is unavailable/,
  ],
  [
    "network failure",
    () => {
      throw new Error("API unreachable");
    },
    /Policy comparison is unavailable/,
  ],
] as const)(
  "shows the appropriate message for a %s",
  async (_, respond, message) => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(respond));
    render(
      await SyntheticCoveragePanel({
        searchParams: Promise.resolve({
          coverage_example: "direct",
          coverage_as_of: "2025-08-01",
        }),
      }),
    );
    expect(screen.getByRole("status").textContent).toMatch(message);
    expect(screen.queryByRole("blockquote")).toBeNull();
    expect(
      screen.queryByRole("heading", { name: "Provisional policy coverage" }),
    ).toBeNull();
  },
);

const examples = [
  ["direct", "addressed in document", "Addressed in document", true],
  ["partial", "partially addressed", "Partially addressed", true],
  [
    "unrelated",
    "no supporting passage found",
    "No supporting passage found",
    false,
  ],
  ["ambiguous", "needs review", "Needs review", false],
] as const;
const revisions = [
  { date: "2025-06-30", snapshot: v28 },
  { date: "2025-07-01", snapshot: v29 },
];

function assessmentResponse(
  { date, snapshot }: (typeof revisions)[number],
  [example, label, , supporting]: (typeof examples)[number],
) {
  const passage = snapshot.passages.find(
    ({ locator }) => locator === "s. 102 (2)",
  )!;
  const sourceSpan = passage.citation;
  const quote = sourceSpan.quote.split("\n(b)")[0];
  const policy = {
    title: "Synthetic policy",
    classification: "synthetic",
    version: example,
    tenant_id: "demo",
    version_id: "policy-version",
  };
  const searched = [
    "Staff attend orientation.",
    "Example surveillance passage.",
  ].map((text, index) => {
    const start = index * 40;
    return {
      id: String(index),
      tenant_id: policy.tenant_id,
      policy_version_id: policy.version_id,
      start,
      end: start + text.length,
      quote: text,
    };
  });

  return {
    status: "assessed",
    source: {
      document: snapshot.document,
      version: snapshot.version,
      locator: "s. 102 (2) (a)",
      citation_url: passage.citation_url,
      obligation: {
        obligation_id: "surveillance",
        review_status: "provisional",
        source: {
          ...sourceSpan,
          quote,
          end: sourceSpan.start + Array.from(quote).length,
        },
      },
    },
    policy,
    searched_excerpts: searched,
    assessment: {
      label,
      as_of: date,
      tenant_id: policy.tenant_id,
      policy_version_id: policy.version_id,
      obligation_id: "surveillance",
      searched_excerpt_ids: searched.map(({ id }) => id),
      supporting_passages: supporting ? [searched[1]] : [],
    },
  };
}

type AssessmentFixture = ReturnType<typeof assessmentResponse>;
const invalidEvidence: [string, (fixture: AssessmentFixture) => void][] = [
  [
    "external source link",
    (fixture) => {
      fixture.source.citation_url = "https://example.test/wrong";
    },
  ],
  [
    "mismatched historical revision",
    (fixture) => {
      fixture.source.version = v28.version;
    },
  ],
  [
    "truncated source quote",
    (fixture) => {
      fixture.source.obligation.source.quote = "Truncated";
    },
  ],
  [
    "foreign tenant excerpt",
    (fixture) => {
      fixture.searched_excerpts[0].tenant_id = "other-tenant";
    },
  ],
  [
    "altered supporting passage",
    (fixture) => {
      fixture.assessment.supporting_passages[0] = {
        ...fixture.assessment.supporting_passages[0],
        quote: "Different text",
      };
    },
  ],
];

it.each(invalidEvidence)("withholds results with an %s", async (_, change) => {
  const response = assessmentResponse(revisions[1], examples[0]);
  change(response);
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(response)));
  render(
    await SyntheticCoveragePanel({
      searchParams: Promise.resolve({
        coverage_example: "direct",
        coverage_as_of: "2025-07-01",
      }),
    }),
  );
  expect(screen.getByRole("status").textContent).toMatch(
    /Policy comparison is unavailable/,
  );
  expect(screen.queryByRole("blockquote")).toBeNull();
  expect(screen.queryByRole("link", { name: /Ontario e-Laws/ })).toBeNull();
});

it.each(
  revisions.flatMap((revision) =>
    examples.map((example) => ({
      revision,
      example,
      name: example[0],
      date: revision.date,
    })),
  ),
)(
  "renders $name with exact source and policy evidence on $date",
  async ({ revision, example, name, date }) => {
    const result = assessmentResponse(revision, example);
    vi.stubEnv("CARETRACE_API_ORIGIN", "https://api.example.test");
    const fetchMock = vi.fn().mockResolvedValue(Response.json(result));
    vi.stubGlobal("fetch", fetchMock);
    render(
      await SyntheticCoveragePanel({
        searchParams: Promise.resolve({
          coverage_example: name,
          coverage_as_of: date,
        }),
      }),
    );

    const expectedUrl = new URL(
      "https://api.example.test/api/v1/synthetic/ipac/coverage",
    );
    expectedUrl.searchParams.set("example", name);
    expectedUrl.searchParams.set("as_of", date);
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith(
      expectedUrl,
      expect.objectContaining({ cache: "no-store", redirect: "error" }),
    );
    expect(
      screen.getByRole("heading", { name: "Provisional policy coverage" }),
    ).toBeTruthy();
    expect(screen.getByText(example[2])).toBeTruthy();
    expect(
      screen.getByRole("link", { name: /Ontario e-Laws/ }).getAttribute("href"),
    ).toBe(result.source.citation_url);
    expect(screen.getAllByRole("blockquote")[0].textContent).toBe(
      result.source.obligation.source.quote,
    );
    const policyRegion = within(
      screen.getByRole("region", { name: "Searched policy passages" }),
    );
    expect(
      policyRegion
        .getAllByRole("blockquote")
        .map((element) => element.textContent),
    ).toEqual(result.searched_excerpts.map(({ quote }) => quote));
    const support = policyRegion.queryByText("Supporting policy excerpt");
    if (example[3]) {
      expect(
        support?.closest("figure")?.querySelector("blockquote")?.textContent,
      ).toBe(result.assessment.supporting_passages[0].quote);
    } else {
      expect(support).toBeNull();
    }
  },
);
