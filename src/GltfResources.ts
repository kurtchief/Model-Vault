// Read the JSON chunk without changing the GLB binary payload.
export function gltfResourceUris(raw: ArrayBuffer, format: 'gltf' | 'glb'): string[] {
  let json: string;
  if (format === 'glb') {
    if (raw.byteLength < 20) throw Error('Invalid GLB header');
    const view = new DataView(raw);
    if (view.getUint32(0, true) !== 0x46546c67 || view.getUint32(4, true) !== 2 ||
        view.getUint32(8, true) !== raw.byteLength || view.getUint32(16, true) !== 0x4e4f534a) {
      throw Error('Invalid GLB header or JSON chunk');
    }
    const length = view.getUint32(12, true);
    if (length % 4 || length > raw.byteLength - 20) throw Error('Invalid GLB JSON length');
    json = new TextDecoder().decode(new Uint8Array(raw, 20, length));
  } else {
    json = new TextDecoder().decode(raw);
  }
  const document: { buffers?: { uri?: unknown }[]; images?: { uri?: unknown }[] } = JSON.parse(json);
  if (!document || typeof document !== 'object' ||
      (document.buffers !== undefined && !Array.isArray(document.buffers)) ||
      (document.images !== undefined && !Array.isArray(document.images))) throw Error('Invalid glTF resources');
  const uris = new Set<string>();
  for (const resource of [...(document.buffers ?? []), ...(document.images ?? [])]) {
    if (!resource || typeof resource !== 'object' || resource.uri === undefined) continue;
    if (typeof resource.uri !== 'string' || !resource.uri) throw Error('Invalid glTF resource URI');
    if (/^data:/i.test(resource.uri)) continue;
    if (/^(?:[a-z][a-z\d+.-]*:|[\\/])/i.test(resource.uri)) throw Error('External glTF URLs are disabled');
    uris.add(resource.uri);
    if (uris.size > 128) throw Error('glTF resource count limit exceeded');
  }
  return [...uris];
}
