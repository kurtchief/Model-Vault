export type ModelCompanionBytes = { path: string; bytes: ArrayBuffer };

function hex(bytes: Uint8Array): string {
  return Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('');
}

async function sha256(bytes: BufferSource): Promise<string> {
  const subtle = globalThis.crypto?.subtle;
  if (!subtle) throw Error('Content-addressed previews require Web Crypto SHA-256');
  return hex(new Uint8Array(await subtle.digest('SHA-256', bytes)));
}

/** Hash the exact primary and companion bytes consumed by a preview load. */
export async function modelContentSha256(
  primary: ArrayBuffer,
  companions: readonly ModelCompanionBytes[],
): Promise<string> {
  const primarySha256 = await sha256(primary);
  const records: [string, number, string][] = [];
  for (const companion of companions) {
    records.push([companion.path, companion.bytes.byteLength, await sha256(companion.bytes)]);
  }
  const ordinal = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);
  records.sort((a, b) => ordinal(a[0], b[0]) || a[1] - b[1] || ordinal(a[2], b[2]));
  const manifest = JSON.stringify(['modelvault-preview-content-v1', primary.byteLength, primarySha256, records]);
  return sha256(new TextEncoder().encode(manifest));
}
