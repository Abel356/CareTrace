import type { paths } from "@caretrace/contracts/api";
import { fetchApi } from "./api";
import { isCalendarDate } from "./calendar-date";

const endpoint = "/api/v1/synthetic/ipac/coverage";
type CoverageOperation = paths[typeof endpoint]["get"];
type CoverageQuery = CoverageOperation["parameters"]["query"];
type CoverageResponse =
  CoverageOperation["responses"][200]["content"]["application/json"];
type Assessment = Extract<CoverageResponse, { status: "assessed" }>;

export type SyntheticCoverage = CoverageResponse | { status: "unavailable" };

export const coverageLabels = {
  "addressed in document": "Addressed in document",
  "partially addressed": "Partially addressed",
  "no supporting passage found": "No supporting passage found",
  "needs review": "Needs review",
} satisfies Record<Assessment["assessment"]["label"], string>;

function hasExactSpan({
  quote,
  start,
  end,
}: {
  quote: string;
  start: number;
  end: number;
}) {
  return (
    typeof quote === "string" &&
    quote.length > 0 &&
    Number.isSafeInteger(start) &&
    start >= 0 &&
    Number.isSafeInteger(end) &&
    end - start === Array.from(quote).length
  );
}

function hasSourceEvidence(source: Assessment["source"], asOf: string) {
  const { citation_url, document, locator, obligation, version } = source;
  const link = new URL(citation_url);
  const { effective_from, effective_until } = version;
  return (
    document.jurisdiction === "CA-ON" &&
    typeof document.title === "string" &&
    document.title.length > 0 &&
    typeof version.version === "string" &&
    /^v[1-9][0-9]*$/.test(version.version) &&
    typeof effective_from === "string" &&
    isCalendarDate(effective_from) &&
    typeof effective_until === "string" &&
    isCalendarDate(effective_until) &&
    effective_from <= asOf &&
    asOf < effective_until &&
    version.document_id === document.id &&
    obligation.source.source_version_id === version.id &&
    obligation.review_status === "provisional" &&
    hasExactSpan(obligation.source) &&
    locator === "s. 102 (2) (a)" &&
    link.href ===
      `https://www.ontario.ca/laws/regulation/220246/${version.version}#BK129`
  );
}

function hasPolicyEvidence(result: Assessment, query: CoverageQuery) {
  const { assessment, policy, searched_excerpts, source } = result;
  if (
    policy.classification !== "synthetic" ||
    policy.version !== query.example ||
    typeof policy.title !== "string" ||
    policy.title.length === 0 ||
    typeof policy.tenant_id !== "string" ||
    typeof policy.version_id !== "string" ||
    assessment.as_of !== query.as_of ||
    assessment.tenant_id !== policy.tenant_id ||
    assessment.policy_version_id !== policy.version_id ||
    assessment.obligation_id !== source.obligation.obligation_id ||
    typeof assessment.label !== "string" ||
    !Object.hasOwn(coverageLabels, assessment.label) ||
    !Array.isArray(searched_excerpts) ||
    searched_excerpts.length === 0 ||
    !Array.isArray(assessment.searched_excerpt_ids) ||
    !Array.isArray(assessment.supporting_passages)
  ) {
    return false;
  }

  const searched = new Map(
    searched_excerpts.map((excerpt) => [excerpt.id, excerpt]),
  );
  const searchedIds = new Set(assessment.searched_excerpt_ids);
  return (
    searched.size === searched_excerpts.length &&
    searchedIds.size === searched.size &&
    searched_excerpts.every(
      (excerpt) =>
        typeof excerpt.id === "string" &&
        searchedIds.has(excerpt.id) &&
        excerpt.tenant_id === policy.tenant_id &&
        excerpt.policy_version_id === policy.version_id &&
        hasExactSpan(excerpt),
    ) &&
    assessment.supporting_passages.every((excerpt) => {
      const original = searched.get(excerpt.id);
      return (
        original &&
        original.tenant_id === excerpt.tenant_id &&
        original.policy_version_id === excerpt.policy_version_id &&
        original.start === excerpt.start &&
        original.end === excerpt.end &&
        original.quote === excerpt.quote
      );
    })
  );
}

export async function getSyntheticCoverage(
  query: CoverageQuery,
): Promise<SyntheticCoverage> {
  try {
    const response = await fetchApi(endpoint, new URLSearchParams(query));
    if (response.ok) {
      const result = (await response.json()) as CoverageResponse | null;
      if (result?.status === "insufficient_evidence") return result;
      if (
        result?.status === "assessed" &&
        hasSourceEvidence(result.source, query.as_of) &&
        hasPolicyEvidence(result, query)
      ) {
        return result;
      }
    }
  } catch {
    return { status: "unavailable" };
  }
  return { status: "unavailable" };
}
