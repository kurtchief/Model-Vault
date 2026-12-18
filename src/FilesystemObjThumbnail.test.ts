import { describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { invoke } from '@tauri-apps/api/core';
import { loadModel, loadModelWithContentSha256 } from './Formats';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));

const bytes = (text: string) => new TextEncoder().encode(text).buffer as ArrayBuffer;

describe('filesystem OBJ thumbnail preview input', () => {
  it('loads referenced material libraries through the filesystem companion IPC', async () => {
    vi.mocked(invoke).mockImplementation(async command => {
      if (command === 'model_bytes') return bytes('mtllib materials/red.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl red\nf 1 2 3') as never;
      if (command === 'model_companion') return bytes('newmtl red\nKd 1 0 0') as never;
      throw Error(`Unexpected command ${command}`);
    });

    const scene = await loadModel(7, 'obj', 11);
    let color: THREE.Color | undefined;
    scene.traverse(node => {
      if (node instanceof THREE.Mesh && node.material instanceof THREE.MeshPhongMaterial) {
        color = node.material.color;
      }
    });

    expect(color?.getHex()).toBe(0xff0000);
    expect(invoke).toHaveBeenNthCalledWith(1, 'model_bytes', { id: 7, locationId: 11 });
    expect(invoke).toHaveBeenNthCalledWith(2, 'model_companion', { id: 7, locationId: 11, relative: 'materials/red.mtl' });
  });

  it('returns a digest of the exact primary and MTL bytes read for preview', async () => {
    vi.mocked(invoke).mockImplementation(async command => {
      if (command === 'model_bytes') return bytes('mtllib materials/red.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl red\nf 1 2 3') as never;
      if (command === 'model_companion') return bytes('newmtl red\nKd 1 0 0') as never;
      throw Error(`Unexpected command ${command}`);
    });

    const loaded = await loadModelWithContentSha256(7, 'obj', 11);
    expect(loaded.contentSha256).toMatch(/^[a-f0-9]{64}$/);
    expect(loaded.object).toBeInstanceOf(THREE.Group);
  });
});
