import { invoke } from '@tauri-apps/api/core';

export type ArchiveModelReference = { id: number; index: number; sourceSha256: string | null };

export async function readArchiveCompanions(
  model: ArchiveModelReference,
  relatives: string[],
): Promise<Map<string, ArrayBuffer>> {
  const paths = [...new Set(relatives)];
  if (!paths.length) return new Map();
  if (paths.length > 128) throw Error('Archive companion count limit exceeded');
  const payload = await invoke<ArrayBuffer>('archive_companions', {
    id: model.id,
    index: model.index,
    sourceSha256: model.sourceSha256,
    relatives: paths,
  });
  const view = new DataView(payload);
  if (payload.byteLength < 4 || view.getUint32(0, true) !== paths.length) {
    throw Error('Invalid archive companion response');
  }
  let offset = 4;
  const result = new Map<string, ArrayBuffer>();
  for (const path of paths) {
    if (offset + 4 > payload.byteLength) throw Error('Truncated archive companion response');
    const size = view.getUint32(offset, true);
    offset += 4;
    if (offset + size > payload.byteLength) throw Error('Truncated archive companion response');
    result.set(path, payload.slice(offset, offset + size));
    offset += size;
  }
  if (offset !== payload.byteLength) throw Error('Invalid archive companion response');
  return result;
}
