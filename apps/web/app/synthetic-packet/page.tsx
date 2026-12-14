import Link from "next/link";
import { notFound } from "next/navigation";
import {
  getSyntheticPacket,
  isPacketPreviewEnabled,
  packetPreviewPath,
} from "../../lib/synthetic-packet";
import { PacketResult } from "./result";

const uuidPattern = "[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}";
const uuid = new RegExp(`^${uuidPattern}$`);

function readId(value: string | string[] | undefined) {
  return typeof value === "string" && uuid.test(value)
    ? value.toLowerCase()
    : "";
}

export default async function PacketPreview({
  searchParams,
}: Pick<PageProps<typeof packetPreviewPath>, "searchParams">) {
  if (!isPacketPreviewEnabled()) notFound();

  const { tenant_id, assessment_id } = await searchParams;
  const tenantId = readId(tenant_id);
  const assessmentId = readId(assessment_id);
  const submitted = tenant_id !== undefined || assessment_id !== undefined;
  const preview =
    tenantId && assessmentId
      ? await getSyntheticPacket({
          tenant_id: tenantId,
          assessment_id: assessmentId,
        })
      : null;

  return (
    <main className="page">
      <Link href="/">Back to workspace</Link>
      <h1>Synthetic packet preview</h1>
      <section className="card" aria-label="Prepared packet lookup">
        <p id="packet-scope">
          Enter the tenant and original assessment IDs from the synthetic demo
          receipt. A reviewer must approve the packet before export.
        </p>
        <form
          action={`${packetPreviewPath}#packet-feedback`}
          method="get"
          aria-describedby="packet-scope"
          className="citation-form packet-form"
        >
          <label>
            Tenant ID
            <input
              name="tenant_id"
              pattern={uuidPattern}
              defaultValue={tenantId}
              autoComplete="off"
              spellCheck={false}
              required
            />
          </label>
          <label>
            Original assessment ID
            <input
              name="assessment_id"
              pattern={uuidPattern}
              defaultValue={assessmentId}
              autoComplete="off"
              spellCheck={false}
              required
            />
          </label>
          <button type="submit">Preview packet</button>
        </form>
        {submitted ? (
          <div id="packet-feedback" tabIndex={-1}>
            {preview ? (
              <PacketResult result={preview} />
            ) : (
              <p role="status">Enter both IDs in UUID format.</p>
            )}
          </div>
        ) : null}
      </section>
    </main>
  );
}
