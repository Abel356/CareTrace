import { isDeepStrictEqual } from "node:util";
import type { paths } from "@caretrace/contracts/api";
import { fetchApi } from "./api";
import { isCalendarDate } from "./calendar-date";

const endpoint = "/api/v1/synthetic/ipac/packet/approval";
type Operation = paths[typeof endpoint]["get"];
type Responses = Operation["responses"];
type Receipt = Responses[200]["content"]["application/json"];
type NotFound = Responses[404]["content"]["application/json"];
type Draft =
  paths["/api/v1/synthetic/ipac/packet"]["get"]["responses"][200]["content"]["application/json"];

function matchesPacketApproval(
  { packet, audit_event: event }: Receipt,
  draft: Draft,
  tenantId: string,
) {
  const { reviewer_id: reviewer, reviewed_at: reviewedAt } =
    packet.approval.review;
  return (
    packet.content.tenant_id === tenantId &&
    packet.approval.packet_sha256 === draft.content_sha256 &&
    isDeepStrictEqual(packet.content, draft.content) &&
    event.tenant_id === tenantId &&
    typeof event.subject_id === "string" &&
    event.subject_id.trim().length > 0 &&
    event.subject_id === draft.content.id &&
    event.action === "export_approved" &&
    typeof event.id === "string" &&
    event.id.trim().length > 0 &&
    Number.isSafeInteger(event.sequence) &&
    event.sequence > 0 &&
    typeof reviewer === "string" &&
    reviewer.trim().length > 0 &&
    event.actor_id === reviewer &&
    typeof reviewedAt === "string" &&
    /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?Z$/.test(
      reviewedAt,
    ) &&
    isCalendarDate(reviewedAt.slice(0, 10)) &&
    event.occurred_at === reviewedAt
  );
}

export async function getSyntheticPacketApproval(
  query: Operation["parameters"]["query"],
  draft: Draft,
) {
  try {
    const response = await fetchApi(endpoint, new URLSearchParams(query));
    if (response.ok) {
      const receipt = (await response.json()) as Receipt;
      if (matchesPacketApproval(receipt, draft, query.tenant_id)) {
        return { status: "recorded", receipt } as const;
      }
    }
    if (response.status === 404) {
      const error = (await response.json()) as NotFound | null;
      if (error?.error?.code === "http_404") {
        return { status: "absent" } as const;
      }
    }
  } catch {
    return { status: "unavailable" } as const;
  }
  return { status: "unavailable" } as const;
}
