import { fetchApi } from "../../../lib/api";
import { readPacketId } from "../../../lib/packet-scope";
import { isPacketPreviewEnabled } from "../../../lib/synthetic-packet";

const headers = { "Cache-Control": "no-store" };
const markdownType = "text/markdown; charset=utf-8";
const attachment = 'attachment; filename="approved-packet.md"';

export async function GET(request: Request) {
  if (!isPacketPreviewEnabled()) {
    return new Response(null, { status: 404, headers });
  }

  const { searchParams } = new URL(request.url);
  const tenant_id = readPacketId(searchParams.get("tenant_id"));
  const assessment_id = readPacketId(searchParams.get("assessment_id"));
  if (!tenant_id || !assessment_id || searchParams.size !== 2) {
    return new Response("Enter both IDs in UUID format.", {
      status: 422,
      headers,
    });
  }

  try {
    const response = await fetchApi(
      "/api/v1/synthetic/ipac/packet/markdown",
      new URLSearchParams({ tenant_id, assessment_id }),
    );
    if (response.status === 404) {
      return new Response("No verified approval matches this packet.", {
        status: 404,
        headers,
      });
    }
    if (
      response.status === 200 &&
      response.headers.get("content-type") === markdownType &&
      response.headers.get("content-disposition") === attachment
    ) {
      return new Response(await response.arrayBuffer(), {
        headers: {
          ...headers,
          "Content-Type": markdownType,
          "Content-Disposition": attachment,
        },
      });
    }
  } catch {
    // A failed or interrupted upstream read cannot produce an attachment.
  }
  return new Response("Packet download is unavailable. Try again.", {
    status: 503,
    headers,
  });
}
