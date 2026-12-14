import type { paths } from "@caretrace/contracts/api";
import { fetchApi } from "./api";

const endpoint = "/api/v1/synthetic/ipac/packet";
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

export async function getSyntheticPacket(query: PacketQuery) {
  try {
    const response = await fetchApi(endpoint, new URLSearchParams(query));
    if (response.ok) {
      const draft = (await response.json()) as Draft | null;
      if (
        draft?.status === "provisional" &&
        hasReviewedScope(draft, query.tenant_id)
      ) {
        return draft;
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
