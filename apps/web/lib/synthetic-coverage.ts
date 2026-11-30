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
        hasSourceEvidence(result.source, query.as_of)
      ) {
        return result;
      }
    }
  } catch {
    return { status: "unavailable" };
  }
  return { status: "unavailable" };
}
