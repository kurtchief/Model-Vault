import { describe, expect, it } from 'vitest';
import { glbBackgroundUnsupportedReason, gltfResourceUris } from './GltfResources';

function glb(document: object): ArrayBuffer {
  const json = new TextEncoder().encode(JSON.stringify(document));
  const length = Math.ceil(json.length / 4) * 4;
  const raw = new ArrayBuffer(20 + length);
  const view = new DataView(raw);
  [0x46546c67, 2, raw.byteLength, length, 0x4e4f534a].forEach((value, i) => view.setUint32(i * 4, value, true));
  const chunk = new Uint8Array(raw, 20);
  chunk.fill(0x20);
  chunk.set(json);
  return raw;
}

describe('glTF resource discovery', () => {
  it('finds external buffers and images in both JSON and binary containers', () => {
    const document = { buffers: [{ uri: 'mesh.bin' }, { uri: 'mesh.bin' }], images: [{ uri: 'textures/color.png' }, { uri: 'data:image/png;base64,AA==' }, { bufferView: 0 }] };
    const json = new TextEncoder().encode(JSON.stringify(document)).buffer as ArrayBuffer;
    expect(gltfResourceUris(json, 'gltf')).toEqual(['mesh.bin', 'textures/color.png']);
    expect(gltfResourceUris(glb(document), 'glb')).toEqual(['mesh.bin', 'textures/color.png']);
  });
  it('rejects malformed containers and remote resources', () => {
    expect(() => gltfResourceUris(new ArrayBuffer(12), 'glb')).toThrow('Invalid GLB header');
    const broken = glb({});
    new DataView(broken).setUint32(12, 0xfffffffc, true);
    expect(() => gltfResourceUris(broken, 'glb')).toThrow('Invalid GLB JSON length');
    expect(() => gltfResourceUris(glb({ images: [{ uri: 'https://example.com/a.png' }] }), 'glb')).toThrow('External glTF URLs');
    expect(() => gltfResourceUris(glb({ buffers: 'invalid' }), 'glb')).toThrow('Invalid glTF resources');
  });

  it('allows background use only when GLB buffers and images are embedded', () => {
    expect(glbBackgroundUnsupportedReason(glb({
      buffers: [{}],
      images: [{ bufferView: 0 }, { uri: 'data:image/png;base64,AA==' }],
    }))).toBeUndefined();
    expect(glbBackgroundUnsupportedReason(glb({
      buffers: [{ uri: 'mesh.bin' }],
    }))).toBe('external-resources');
    expect(glbBackgroundUnsupportedReason(glb({
      images: [{ uri: 'https://example.invalid/image.png' }],
    }))).toBe('external-resources');
    expect(glbBackgroundUnsupportedReason(glb({ extensionsUsed: ['KHR_texture_basisu'] })))
      .toBe('basis-texture-transcoding');
    expect(() => glbBackgroundUnsupportedReason(new ArrayBuffer(12))).toThrow('Invalid GLB header');
  });
});
