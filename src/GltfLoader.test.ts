import { afterEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { invoke } from '@tauri-apps/api/core';
import { parseModel, parseModelForWorker } from './Formats';
import { DeferredGltfThumbnailError } from './GltfResources';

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

function triangleGlb(): ArrayBuffer {
  const json = new TextEncoder().encode(JSON.stringify({
    asset: { version: '2.0' },
    buffers: [{ byteLength: 36 }],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: 36 }],
    accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
    nodes: [{ mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
  }));
  const jsonLength = Math.ceil(json.length / 4) * 4;
  const binary = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]);
  const raw = new ArrayBuffer(28 + jsonLength + binary.byteLength);
  const view = new DataView(raw);
  [0x46546c67, 2, raw.byteLength, jsonLength, 0x4e4f534a].forEach((value, i) => view.setUint32(i * 4, value, true));
  new Uint8Array(raw, 20, jsonLength).fill(0x20);
  new Uint8Array(raw, 20, jsonLength).set(json);
  const binaryHeader = 20 + jsonLength;
  view.setUint32(binaryHeader, binary.byteLength, true);
  view.setUint32(binaryHeader + 4, 0x004e4942, true);
  new Uint8Array(raw, binaryHeader + 8).set(new Uint8Array(binary.buffer));
  return raw;
}

function triangleGltf(): ArrayBuffer {
  return new TextEncoder().encode(JSON.stringify({
    asset: { version: '2.0' },
    buffers: [{ uri: 'data:application/octet-stream;base64,AAAAAAAAAAAAAAAAAACAPwAAAAAAAAAAAAAAAAAAgD8AAAAA', byteLength: 36 }],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: 36 }],
    accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [1, 1, 0] }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
    nodes: [{ mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
  })).buffer as ArrayBuffer;
}

function triangleFbx(): ArrayBuffer {
  const text = `; FBX 7.4.0 project file
FBXHeaderExtension: {
\tFBXHeaderVersion: 1003
\tFBXVersion: 7400
}
GlobalSettings: {
\tVersion: 1000
}
Objects: {
\tGeometry: 1001, "Geometry::Triangle", "Mesh" {
\t\tGeometryVersion: 124
\t\tVertices: *9 {
\t\t\ta: 0,0,0,1,0,0,0,1,0
\t\t}
\t\tPolygonVertexIndex: *3 {
\t\t\ta: 0,1,-3
\t\t}
\t}
\tModel: 1002, "Model::Triangle", "Mesh" {
\t\tVersion: 232
\t\tShading: T
\t\tCulling: "CullingOff"
\t}
}
Connections: {
\tC: "OO",1001,1002
\tC: "OO",1002,0
}`;
  return new TextEncoder().encode(text).buffer as ArrayBuffer;
}

describe('glTF companion loading', () => {
  afterEach(() => vi.unstubAllGlobals());
  it('parses self-contained GLB geometry in the worker-safe loader', async () => {
    vi.stubGlobal('ProgressEvent', class extends Event {});
    const scene = await parseModelForWorker(triangleGlb(), 'glb');
    const mesh = scene.getObjectByProperty('type', 'Mesh') as THREE.Mesh;
    expect(mesh.geometry.getAttribute('position').count).toBe(3);
    expect(mesh.geometry.getAttribute('position').getX(1)).toBe(1);
  });

  it('parses data-embedded glTF geometry in the worker-safe loader', async () => {
    vi.stubGlobal('ProgressEvent', class extends Event {});
    const scene = await parseModelForWorker(triangleGltf(), 'gltf');
    const mesh = scene.getObjectByProperty('type', 'Mesh') as THREE.Mesh;
    expect(mesh.geometry.getAttribute('position').count).toBe(3);
    expect(mesh.geometry.getAttribute('position').getX(1)).toBe(1);
  });

  it('parses texture-independent FBX geometry in the worker-safe loader', async () => {
    const scene = await parseModelForWorker(triangleFbx(), 'fbx');
    const mesh = scene.getObjectByProperty('type', 'Mesh') as THREE.Mesh;
    expect(mesh.geometry.getAttribute('position').count).toBe(3);
    expect(mesh.geometry.getAttribute('position').getX(1)).toBe(1);
  });

  it('classifies external GLB and glTF resources as deferred before loader access', async () => {
    await expect(async () => parseModelForWorker(container({ buffers: [{ uri: 'mesh.bin' }] }), 'glb'))
      .rejects.toMatchObject<Partial<DeferredGltfThumbnailError>>({
        name: 'DeferredGltfThumbnailError',
        reason: 'external-resources',
      });
    await expect(async () => parseModelForWorker(
      new TextEncoder().encode(JSON.stringify({ images: [{ uri: 'textures/color.png' }] })).buffer as ArrayBuffer,
      'gltf',
    )).rejects.toMatchObject<Partial<DeferredGltfThumbnailError>>({
      name: 'DeferredGltfThumbnailError',
      reason: 'external-resources',
    });
    expect(invoke).not.toHaveBeenCalled();
  });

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

  it('uses changed companion bytes when unchanged glTF is reopened', async () => {
    vi.stubGlobal('ProgressEvent', class extends Event {});
    const first = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]);
    const second = new Float32Array([2, 0, 0, 1, 0, 0, 0, 1, 0]);
    let reads = 0;
    vi.mocked(invoke).mockImplementation(async () => (reads++ === 0 ? first : second).buffer);
    const document = {
      asset: { version: '2.0' }, buffers: [{ uri: 'triangle.bin', byteLength: first.byteLength }],
      bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: first.byteLength }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: 'VEC3', min: [0, 0, 0], max: [2, 1, 0] }],
      meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
      nodes: [{ mesh: 0 }], scenes: [{ nodes: [0] }], scene: 0,
    };
    const unchangedModel = container(document);
    const firstScene = await parseModel(unchangedModel, 'glb', 7, undefined, 11);
    const secondScene = await parseModel(unchangedModel, 'glb', 7, undefined, 11);
    const firstMesh = firstScene.getObjectByProperty('type', 'Mesh') as THREE.Mesh;
    const secondMesh = secondScene.getObjectByProperty('type', 'Mesh') as THREE.Mesh;

    expect(firstMesh.geometry.getAttribute('position').getX(0)).toBe(0);
    expect(secondMesh.geometry.getAttribute('position').getX(0)).toBe(2);
    expect(invoke).toHaveBeenCalledTimes(2);
    expect(first.byteLength).toBe(second.byteLength);
  });
});
