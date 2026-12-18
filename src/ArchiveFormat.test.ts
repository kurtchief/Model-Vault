import { afterEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { DeferredObjThumbnailError } from './ObjMaterials';

const { invokeMock } = vi.hoisted(() => ({ invokeMock: vi.fn() }));
vi.mock('@tauri-apps/api/core', () => ({ invoke: invokeMock }));
afterEach(() => vi.unstubAllGlobals());

function framed(values: Uint8Array[]) {
  const buffer = new ArrayBuffer(4 + values.reduce((sum, value) => sum + 4 + value.byteLength, 0));
  const view = new DataView(buffer);
  view.setUint32(0, values.length, true);
  let offset = 4;
  for (const value of values) {
    view.setUint32(offset, value.byteLength, true);
    offset += 4;
    new Uint8Array(buffer, offset, value.byteLength).set(value);
    offset += value.byteLength;
  }
  return buffer;
}

describe('archived model format dispatch', () => {
  it('loads OBJ material libraries through one verified archive companion batch', async () => {
    invokeMock.mockResolvedValue(framed([
      new TextEncoder().encode('newmtl red\nKd 1 0 0'),
    ]));
    const { parseModel, parseModelForWorker } = await import('./Formats');
    const source = new TextEncoder().encode(
      'mtllib materials/red.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl red\nf 1 2 3',
    ).buffer;
    await expect(parseModelForWorker(source, 'obj')).rejects.toBeInstanceOf(DeferredObjThumbnailError);
    expect(invokeMock).not.toHaveBeenCalled();
    const model = await parseModel(source, 'obj', 12, {
      id: 12, index: 4, sourceSha256: 'b'.repeat(64),
    });
    let color: THREE.Color | undefined;
    model.traverse(node => {
      if (node instanceof THREE.Mesh && node.material instanceof THREE.MeshPhongMaterial) color = node.material.color;
    });
    expect(color?.getHex()).toBe(0xff0000);
    expect(invokeMock).toHaveBeenCalledTimes(1);
    expect(invokeMock).toHaveBeenCalledWith('archive_companions', {
      id: 12,
      index: 4,
      sourceSha256: 'b'.repeat(64),
      relatives: ['materials/red.mtl'],
    });
  });

  it('loads glTF buffers through a verified archive companion batch', async () => {
    class ProgressEventShim extends Event {
      readonly lengthComputable: boolean;
      readonly loaded: number;
      readonly total: number;

      constructor(type: string, init: ProgressEventInit = {}) {
        super(type);
        this.lengthComputable = init.lengthComputable ?? false;
        this.loaded = init.loaded ?? 0;
        this.total = init.total ?? 0;
      }
    }
    vi.stubGlobal('ProgressEvent', ProgressEventShim);
    const binary = new Uint8Array(44);
    binary.set(new Uint8Array(new Float32Array([
      0, 0, 0,
      1, 0, 0,
      0, 1, 0,
    ]).buffer));
    binary.set(new Uint8Array(new Uint16Array([0, 1, 2]).buffer), 36);
    invokeMock.mockResolvedValue(framed([binary]));
    const { parseModel } = await import('./Formats');
    const document = {
      asset: { version: '2.0' },
      buffers: [{ uri: 'mesh.bin', byteLength: binary.byteLength }],
      bufferViews: [
        { buffer: 0, byteOffset: 0, byteLength: 36, target: 34962 },
        { buffer: 0, byteOffset: 36, byteLength: 6, target: 34963 },
      ],
      accessors: [
        { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] },
        { bufferView: 1, componentType: 5123, count: 3, type: 'SCALAR', min: [0], max: [2] },
      ],
      meshes: [{ primitives: [{ attributes: { POSITION: 0 }, indices: 1 }] }],
      nodes: [{ mesh: 0 }],
      scenes: [{ nodes: [0] }],
      scene: 0,
    };
    const source = new TextEncoder().encode(JSON.stringify(document)).buffer;
    const model = await parseModel(source, 'gltf', 19, {
      id: 19, index: 7, sourceSha256: 'c'.repeat(64),
    });
    let meshCount = 0;
    model.traverse(node => {
      if (node instanceof THREE.Mesh) meshCount += 1;
    });
    expect(meshCount).toBe(1);
    expect(invokeMock).toHaveBeenCalledTimes(1);
    expect(invokeMock).toHaveBeenCalledWith('archive_companions', {
      id: 19,
      index: 7,
      sourceSha256: 'c'.repeat(64),
      relatives: ['mesh.bin'],
    });
  });
});
