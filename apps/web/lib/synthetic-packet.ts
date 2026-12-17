import type { paths } from "@caretrace/contracts/api";
import { fetchApi } from "./api";
import { isCalendarDate } from "./calendar-date";
import { getSyntheticPacketApproval } from "./synthetic-packet-approval";

const endpoint = "/api/v1/synthetic/ipac/packet";
export const packetPreviewPath = "/synthetic-packet";

export function isPacketPreviewEnabled() {
  return (
    (process.env.NODE_ENV === "development" ||
      process.env.NODE_ENV === "test") &&
    process.env.CARETRACE_ENABLE_SYNTHETIC_PACKET_PREVIEW === "true"
  );
}

type Operation = paths[typeof endpoint]["get"];
export type PacketQuery = Operation["parameters"]["query"];
type Responses = Operation["responses"];
type Draft = Responses[200]["content"]["application/json"];
type NotFound = Responses[404]["content"]["application/json"];

function hasReviewedScope(draft: Draft, tenantId: string) {
  const { content, content_sha256 } = draft;
  if (
    typeof content_sha256 !== "string" ||
    !/^[a-f0-9]{64}$/.test(content_sha256) ||
    content.tenant_id !== tenantId ||
    !Array.isArray(content.checklist) ||
    content.checklist.length !== 1
  ) {
    return false;
  }
  const [item] = content.checklist;
  return (
    item.tenant_id === tenantId &&
    item.state === "reviewed" &&
    typeof item.review?.reason === "string" &&
    typeof item.description === "string" &&
    typeof item.rationale === "string"
  );
}

function getPacketCitation({ content }: Draft) {
  const [item] = content.checklist;
  const span = item.source;
  const source = content.sources.find(
    ({ version }) => version.id === span.source_version_id,
  );
  const section = source?.sections.find(
    (section) => section.id === span.section_id,
  );
  if (!source || !section) return null;

  const { document, version } = source;
  const { effective_from, effective_until } = version;
  const versionUrl = `https://www.ontario.ca/laws/regulation/220246/${version.version}`;
  if (
    typeof content.as_of !== "string" ||
    !isCalendarDate(content.as_of) ||
    typeof effective_from !== "string" ||
    !isCalendarDate(effective_from) ||
    typeof effective_until !== "string" ||
    !isCalendarDate(effective_until) ||
    content.as_of < effective_from ||
    content.as_of >= effective_until ||
    document.jurisdiction !== "CA-ON" ||
    typeof document.title !== "string" ||
    version.document_id !== document.id ||
    section.source_version_id !== version.id ||
    typeof version.version !== "string" ||
    !/^v[1-9][0-9]*$/.test(version.version) ||
    version.version_url !== versionUrl ||
    section.citation_url !== `${versionUrl}#BK129` ||
    typeof section.locator !== "string" ||
    typeof section.text !== "string" ||
    typeof span.quote !== "string" ||
    span.quote.length === 0 ||
    !Number.isSafeInteger(span.start) ||
    !Number.isSafeInteger(span.end) ||
    span.start < 0 ||
    span.end - span.start !== Array.from(span.quote).length ||
    Array.from(section.text).slice(span.start, span.end).join("") !== span.quote
  ) {
    return null;
  }
  return { item, document, section, version };
}

export async function getSyntheticPacket(query: PacketQuery) {
  try {
    const response = await fetchApi(endpoint, new URLSearchParams(query));
    if (response.ok) {
      const draft = (await response.json()) as Draft | null;
      if (
        draft?.status === "provisional" &&
        hasReviewedScope(draft, query.tenant_id)
      ) {
        const citation = getPacketCitation(draft);
        if (citation) {
          const approval = await getSyntheticPacketApproval(query, draft);
          return { ...draft, citation, approval };
        }
      }
    }
    if (response.status === 404) {
      const error = (await response.json()) as NotFound | null;
      if (error?.error?.code === "http_404") {
        return { status: "insufficient_evidence" } as const;
      }
    }
  } catch {
    return { status: "unavailable" } as const;
  }
  return { status: "unavailable" } as const;
}
