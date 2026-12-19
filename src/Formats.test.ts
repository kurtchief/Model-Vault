import { describe, expect, it } from 'vitest';
import { parseOff } from './Formats';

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
