import { describe, expect, it, vi } from 'vitest';
import * as THREE from 'three';

const { invokeMock } = vi.hoisted(() => ({ invokeMock: vi.fn() }));
vi.mock('@tauri-apps/api/core', () => ({ invoke: invokeMock }));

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
    const { parseModel } = await import('./Formats');
    const source = new TextEncoder().encode(
      'mtllib materials/red.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl red\nf 1 2 3',
    ).buffer;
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
});
