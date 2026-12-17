import { afterEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { invoke } from '@tauri-apps/api/core';
import { parseModel } from './Formats';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));

function container(json: object): ArrayBuffer {
  const bytes = new TextEncoder().encode(JSON.stringify(json));
  const size = Math.ceil(bytes.length / 4) * 4;
  const raw = new ArrayBuffer(20 + size);
  const view = new DataView(raw);
  [0x46546c67, 2, raw.byteLength, size, 0x4e4f534a].forEach((v, i) => view.setUint32(i * 4, v, true));
  const chunk = new Uint8Array(raw, 20);
  chunk.fill(0x20);
  chunk.set(bytes);
  return raw;
}

describe('glTF companion loading', () => {
  afterEach(() => vi.unstubAllGlobals());
  it('loads an external binary buffer for a GLB scene', async () => {
    vi.stubGlobal('ProgressEvent', class extends Event {});
    const vertices = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]);
    vi.mocked(invoke).mockResolvedValue(vertices.buffer);
    const document = {
      asset: { version: '2.0' }, buffers: [{ uri: 'triangle.bin', byteLength: vertices.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: vertices.byteLength }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] }],
      meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
      nodes: [{ mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
    };
    const scene = await parseModel(container(document), 'glb', 7, undefined, 11);
    let positions = 0;
    scene.traverse(object => {
      if (object instanceof THREE.Mesh) positions += object.geometry.getAttribute('position').count;
    });
    expect(positions).toBe(3);
    expect(invoke).toHaveBeenCalledWith('model_companion', { id: 7, locationId: 11, relative: 'triangle.bin' });
  });
});
