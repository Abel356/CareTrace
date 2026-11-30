import type { paths } from "@caretrace/contracts/api";
import { fetchApi } from "./api";

const endpoint = "/api/v1/synthetic/ipac/coverage";
type CoverageOperation = paths[typeof endpoint]["get"];
type CoverageQuery = CoverageOperation["parameters"]["query"];
type CoverageResponse =
  CoverageOperation["responses"][200]["content"]["application/json"];

export type SyntheticCoverage = CoverageResponse | { status: "unavailable" };

export async function getSyntheticCoverage(
  query: CoverageQuery,
): Promise<SyntheticCoverage> {
  try {
    const response = await fetchApi(endpoint, new URLSearchParams(query));
    if (response.ok) {
      const result = (await response.json()) as CoverageResponse | null;
      if (result?.status === "insufficient_evidence") return result;
      if (result?.status === "assessed") return result;
    }
  } catch {
    return { status: "unavailable" };
  }
  return { status: "unavailable" };
}
