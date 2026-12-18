export const packetIdPattern =
  "[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}";
const packetId = new RegExp(`^${packetIdPattern}$`);

export function readPacketId(value: unknown) {
  return typeof value === "string" && packetId.test(value)
    ? value.toLowerCase()
    : "";
}
