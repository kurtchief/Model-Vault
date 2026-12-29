import { afterEach, describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { invoke } from '@tauri-apps/api/core';
import { parseModelForWorker } from './Formats';
import { DeferredObjThumbnailError, objMaterialLibraries } from './ObjMaterials';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));

const bytes = (source: string) => new TextEncoder().encode(source).buffer as ArrayBuffer;
const triangle = 'v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3';

describe('OBJ background thumbnail resources', () => {
  afterEach(() => vi.clearAllMocks());

  it('parses raw geometry-only OBJ files in the worker-safe loader', async () => {
    const scene = await parseModelForWorker(bytes(triangle), 'obj');
    const mesh = scene.getObjectByProperty('type', 'Mesh') as THREE.Mesh;

    expect(mesh.geometry.getAttribute('position').count).toBe(3);
    expect(mesh.geometry.getAttribute('position').getX(1)).toBe(1);
    expect(invoke).not.toHaveBeenCalled();
  });

  it('ignores comments and blank material directives during worker classification', async () => {
    const source = `# mtllib commented-out.mtl\nmtllib   \n${triangle}`;

    expect(objMaterialLibraries(source)).toEqual([]);
    await expect(parseModelForWorker(bytes(source), 'OBJ')).resolves.toBeTruthy();
  });

  it('defers OBJ material-library references to the companion-aware preview path', async () => {
    const source = `  MtLlIb materials\\red.mtl  \n${triangle}`;

    expect(objMaterialLibraries(source)).toEqual(['materials\\red.mtl']);
    await expect(parseModelForWorker(bytes(source), 'obj')).rejects.toBeInstanceOf(DeferredObjThumbnailError);
    expect(invoke).not.toHaveBeenCalled();
  });
});
