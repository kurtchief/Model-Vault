import { describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';
import { companionPath, parseObjWithMaterials } from './ObjMaterials';

const bytes = (text: string) => new TextEncoder().encode(text).buffer as ArrayBuffer;
const obj = 'mtllib materials/red.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl red\nf 1 2 3';

describe('OBJ material companions', () => {
  it('resolves references within the model folder and rejects escapes and URLs', () => {
    expect(companionPath('materials/', '../textures/red.png')).toBe('textures/red.png');
    expect(companionPath('', './materials\\red.mtl')).toBe('materials/red.mtl');
    for (const reference of ['../outside.png', '/absolute.png', 'https://example.com/a.png', 'C:\\a.png', 'a.png?query']) {
      expect(() => companionPath('', reference)).toThrow();
    }
  });

  it('loads a referenced material and preserves its color', async () => {
    const read = vi.fn(async () => bytes('newmtl red\nKd 1 0 0'));
    const root = await parseObjWithMaterials(obj, read);
    let color: THREE.Color | undefined;
    root.traverse(node => {
      if (node instanceof THREE.Mesh && node.material instanceof THREE.MeshPhongMaterial) color = node.material.color;
    });
    expect(read).toHaveBeenCalledWith('materials/red.mtl');
    expect(color?.getHex()).toBe(0xff0000);
  });

  it('loads archive material libraries through a batch reader', async () => {
    const read = vi.fn(async () => bytes('unexpected individual read'));
    const readBatch = vi.fn(async (paths: string[]) => new Map(paths.map(path => [path, bytes('newmtl red\nKd 1 0 0')])));
    const root = await parseObjWithMaterials(obj, read, readBatch);
    let color: THREE.Color | undefined;
    root.traverse(node => {
      if (node instanceof THREE.Mesh && node.material instanceof THREE.MeshPhongMaterial) color = node.material.color;
    });
    expect(readBatch).toHaveBeenCalledWith(['materials/red.mtl']);
    expect(read).not.toHaveBeenCalled();
    expect(color?.getHex()).toBe(0xff0000);
  });

  it('reads changed filesystem material bytes again for an unchanged OBJ', async () => {
    let material = 'newmtl red\nKd 1 0 0';
    const read = vi.fn(async () => bytes(material));
    const colors: number[] = [];
    for (let i = 0; i < 2; i++) {
      const root = await parseObjWithMaterials(obj, read);
      root.traverse(node => {
        if (node instanceof THREE.Mesh && node.material instanceof THREE.MeshPhongMaterial) {
          colors.push(node.material.color.getHex());
        }
      });
      material = 'newmtl red\nKd 0 0 1';
    }
    expect(read).toHaveBeenCalledTimes(2);
    expect(colors).toEqual([0xff0000, 0x0000ff]);
  });

  it('rejects external texture references before attempting to read them', async () => {
    const read = vi.fn(async () => bytes('newmtl red\nmap_Kd https://example.com/red.png'));
    await expect(parseObjWithMaterials(obj, read)).rejects.toThrow('Unsafe model companion path');
    expect(read).toHaveBeenCalledTimes(1);
  });
});
