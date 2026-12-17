import { isDeepStrictEqual } from "node:util";
import type { paths } from "@caretrace/contracts/api";
import { isCalendarDate } from "./calendar-date";

type Operation = paths["/api/v1/synthetic/ipac/packet/approval"]["get"];
type Receipt = Operation["responses"][200]["content"]["application/json"];
type Draft =
  paths["/api/v1/synthetic/ipac/packet"]["get"]["responses"][200]["content"]["application/json"];

export function matchesPacketApproval(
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
