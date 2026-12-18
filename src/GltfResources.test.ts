import { describe, expect, it } from 'vitest';
import { DeferredGltfThumbnailError, gltfBackgroundUnsupportedReason, gltfResourceUris } from './GltfResources';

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
    expect(gltfBackgroundUnsupportedReason(glb({
      buffers: [{}],
      images: [{ bufferView: 0 }, { uri: 'data:image/png;base64,AA==' }],
    }), 'glb')).toBeUndefined();
    expect(gltfBackgroundUnsupportedReason(glb({
      buffers: [{ uri: 'mesh.bin' }],
    }), 'glb')).toBe('external-resources');
    expect(gltfBackgroundUnsupportedReason(glb({
      images: [{ uri: 'https://example.invalid/image.png' }],
    }), 'glb')).toBe('external-resources');
    expect(gltfBackgroundUnsupportedReason(glb({ extensionsUsed: ['KHR_texture_basisu'] }), 'glb'))
      .toBe('basis-texture-transcoding');
    expect(gltfBackgroundUnsupportedReason(new TextEncoder().encode(JSON.stringify({
      buffers: [{ uri: 'data:application/octet-stream;base64,AA==' }],
    })).buffer as ArrayBuffer, 'gltf')).toBeUndefined();
    expect(gltfBackgroundUnsupportedReason(new TextEncoder().encode(JSON.stringify({
      buffers: [{ uri: 'mesh.bin' }],
    })).buffer as ArrayBuffer, 'gltf')).toBe('external-resources');
    expect(() => gltfBackgroundUnsupportedReason(new ArrayBuffer(12), 'glb')).toThrow('Invalid GLB header');
  });

  it('retains a typed deferral reason across the worker boundary', () => {
    const error = new DeferredGltfThumbnailError('external-resources');
    expect(new DeferredGltfThumbnailError(error.reason)).toMatchObject({
      name: 'DeferredGltfThumbnailError',
      reason: 'external-resources',
    });
  });
});
