import { afterEach, describe, expect, it, vi } from 'vitest';
import { invoke } from '@tauri-apps/api/core';
import { DeferredFbxThumbnailError, fbxTextures } from './FbxResources';
import { parseModel, parseModelForWorker } from './Formats';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));
vi.mock('three/addons/loaders/FBXLoader.js', () => ({
  FBXLoader: class { parse() { return {}; } },
}));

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

  it('defers sidecar-dependent FBX thumbnail jobs before texture loading', async () => {
    const external = encode('Video: 1, "Video::image", "Clip" { RelativeFilename: "textures/color.png" }').buffer as ArrayBuffer;
    const embedded = encode('Video: 1, "Video::image", "Clip" { Content: , "base64data" RelativeFilename: "textures/color.png" }').buffer as ArrayBuffer;
    expect(fbxTextures(external, true)).toHaveLength(1);
    expect(fbxTextures(embedded, true)).toHaveLength(0);
    await expect(async () => parseModelForWorker(external, 'fbx')).rejects.toMatchObject({
      name: 'DeferredFbxThumbnailError',
    } satisfies Partial<DeferredFbxThumbnailError>);
    expect(invoke).not.toHaveBeenCalled();
  });

  it('reads changed texture bytes when unchanged FBX is reopened', async () => {
    const payloads: Promise<string>[] = [];
    let objectUrl = 0;
    vi.spyOn(URL, 'createObjectURL').mockImplementation(blob => {
      payloads.push((blob as Blob).text());
      return `blob:fbx-test-${objectUrl++}`;
    });
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
    const first = 'texture-alpha';
    const second = 'texture-bravo';
    let reads = 0;
    vi.mocked(invoke).mockImplementation(async () => encode(reads++ === 0 ? first : second).buffer);
    const unchangedModel = encode(`; FBX 7.4.0 project file
      FBXHeaderExtension: { FBXHeaderVersion: 1003 FBXVersion: 7400 }
      Objects: {
        Video: 1, "Video::image", "Clip" {
          RelativeFilename: "textures/color.png"
        }
      }`).buffer as ArrayBuffer;

    await parseModel(unchangedModel, 'fbx', 7, undefined, 11);
    await parseModel(unchangedModel, 'fbx', 7, undefined, 11);

    expect(invoke).toHaveBeenCalledTimes(2);
    expect(invoke).toHaveBeenNthCalledWith(1, 'model_companion', { id: 7, locationId: 11, relative: 'textures/color.png' });
    expect(invoke).toHaveBeenNthCalledWith(2, 'model_companion', { id: 7, locationId: 11, relative: 'textures/color.png' });
    expect(first.length).toBe(second.length);
    expect(await Promise.all(payloads)).toEqual([first, second]);
    expect(payloads).toHaveLength(2);
  });

  afterEach(() => vi.restoreAllMocks());
});
