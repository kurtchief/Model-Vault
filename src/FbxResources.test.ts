import { describe, expect, it } from 'vitest';
import { fbxTextures } from './FbxResources';

const encode = (text: string) => new TextEncoder().encode(text);
function binary(version: number, embedded: boolean): ArrayBuffer {
  const wide = version >= 7500, width = wide ? 8 : 4, header = width * 3 + 1;
  const string = (text: string) => {
    const bytes = encode(text), data = new Uint8Array(5 + bytes.length);
    data[0] = 83;
    new DataView(data.buffer).setUint32(1, bytes.length, true);
    data.set(bytes, 5);
    return data;
  };
  type Node = { name: string; property?: Uint8Array; children?: Node[] };
  const root: Node = { name: 'Objects', children: [{ name: 'Video', children: [
    { name: 'RelativeFilename', property: string('textures/color.png') },
    ...(embedded ? [{ name: 'Content', property: string('base64') }] : []),
  ] }] };
  const size = (node: Node): number => header + encode(node.name).length + (node.property?.length ?? 0) +
    (node.children ? node.children.reduce((n, child) => n + size(child), 0) + header : 0);
  const raw = new ArrayBuffer(27 + size(root) + header), bytes = new Uint8Array(raw), view = new DataView(raw);
  bytes.set(encode('Kaydara FBX Binary  \0\x1a\0'));
  view.setUint32(23, version, true);
  function write(node: Node, start: number): number {
    const end = start + size(node), name = encode(node.name), prop = node.property ?? new Uint8Array();
    const set = (at: number, value: number) => wide ? view.setBigUint64(at, BigInt(value), true) : view.setUint32(at, value, true);
    set(start, end); set(start + width, prop.length ? 1 : 0); set(start + width * 2, prop.length);
    bytes[start + width * 3] = name.length;
    bytes.set(name, start + header);
    bytes.set(prop, start + header + name.length);
    let cursor = start + header + name.length + prop.length;
    for (const child of node.children ?? []) cursor = write(child, cursor);
    return end;
  }
  write(root, 27);
  return raw;
}

describe('FBX texture references', () => {
  it('reads binary references in both node formats and skips embedded content', () => {
    for (const version of [7400, 7500]) {
      expect(fbxTextures(binary(version, false))).toEqual([{ loaderName: 'textures/color.png', relative: 'textures/color.png' }]);
      expect(fbxTextures(binary(version, true))).toEqual([]);
    }
  });
  it('reads ASCII video references and rejects paths outside the model folder', () => {
    const video = (name: string) => encode(`Video: 1, "Video::image", "Clip" {\n RelativeFilename: "${name}"\n}`).buffer as ArrayBuffer;
    expect(fbxTextures(video('textures/color.png'))).toEqual([{ loaderName: 'textures/color.png', relative: 'textures/color.png' }]);
    expect(() => fbxTextures(video('../private.png'))).toThrow();
    expect(() => fbxTextures(video('https://example.com/a.png'))).toThrow();
  });
});
