import type { paths } from "@caretrace/contracts/api";
import { fetchApi } from "./api";

const endpoint = "/api/v1/synthetic/ipac/packet";
type Operation = paths[typeof endpoint]["get"];
export type PacketQuery = Operation["parameters"]["query"];
type Responses = Operation["responses"];
type Draft = Responses[200]["content"]["application/json"];
type NotFound = Responses[404]["content"]["application/json"];

export async function getSyntheticPacket(query: PacketQuery) {
  try {
    const response = await fetchApi(endpoint, new URLSearchParams(query));
    if (response.ok) {
      const draft = (await response.json()) as Draft | null;
      if (draft?.status === "provisional") return draft;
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
