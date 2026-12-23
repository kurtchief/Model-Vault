import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { parseModel, parseOff } from './Formats';

describe('binary PLY conversion output preview', () => {
  it('opens the service triangle PLY schema as a mesh in Three.js', async () => {
    const header = new TextEncoder().encode('ply\nformat binary_little_endian 1.0\n' +
      'element vertex 3\nproperty float x\nproperty float y\nproperty float z\n' +
      'property float nx\nproperty float ny\nproperty float nz\n' +
      'element face 1\nproperty list uchar uint vertex_indices\nend_header\n');
    const bytes = new ArrayBuffer(header.byteLength + 3 * 24 + 13);
    new Uint8Array(bytes).set(header);
    const view = new DataView(bytes);
    const points = [[0,0,0],[1,0,0],[0,1,0]];
    points.forEach((point, index) => {
      [...point,0,0,1].forEach((value, axis) => view.setFloat32(header.byteLength + index * 24 + axis * 4, value, true));
    });
    const face = header.byteLength + 3 * 24;
    view.setUint8(face, 3);
    [0,1,2].forEach((index, offset) => view.setUint32(face + 1 + offset * 4, index, true));

    const object = await parseModel(bytes, 'ply');
    expect(object).toBeInstanceOf(THREE.Mesh);
    const geometry = (object as THREE.Mesh).geometry;
    expect(geometry.getAttribute('position').count).toBe(3);
    expect(geometry.getAttribute('normal').getZ(0)).toBeCloseTo(1);
    geometry.dispose();
  });
});

describe('OFF polygon parsing', () => {
  it('triangulates a concave L-shaped face without filling its notch', () => {
    const geometry = parseOff(`OFF
6 1 0
0 0 0
2 0 0
2 1 0
1 1 0
1 2 0
0 2 0
6 0 1 2 3 4 5`);
    const position = geometry.getAttribute('position');
    const index = geometry.getIndex();
    expect(index?.count).toBe(12);

    let area = 0;
    for (let offset = 0; index && offset < index.count; offset += 3) {
      const a = index.getX(offset);
      const b = index.getX(offset + 1);
      const c = index.getX(offset + 2);
      const ax = position.getX(a), ay = position.getY(a);
      const bx = position.getX(b), by = position.getY(b);
      const cx = position.getX(c), cy = position.getY(c);
      area += Math.abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2;
    }
    expect(area).toBeCloseTo(3);
    geometry.dispose();
  });

  it('rejects coordinates that overflow the Float32 geometry representation', () => {
    expect(() => parseOff('OFF\n3 1 0\n0 0 0\n3.5e38 0 0\n0 1 0\n3 0 1 2'))
      .toThrow('Invalid OFF coordinate');
  });
});
