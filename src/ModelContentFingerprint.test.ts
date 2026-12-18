import { describe, expect, it } from 'vitest';
import { modelContentSha256 } from './ModelContentFingerprint';

const bytes = (value: string) => new TextEncoder().encode(value).buffer as ArrayBuffer;

describe('preview content fingerprints', () => {
  it('changes when primary content changes without changing its size', async () => {
    const before = await modelContentSha256(bytes('mesh-A'), []);
    const after = await modelContentSha256(bytes('mesh-B'), []);
    expect(before).toHaveLength(64);
    expect(after).not.toBe(before);
  });

  it('changes when a companion changes without changing its path or size', async () => {
    const primary = bytes('mesh');
    const before = await modelContentSha256(primary, [{ path: 'materials/color.mtl', bytes: bytes('red') }]);
    const after = await modelContentSha256(primary, [{ path: 'materials/color.mtl', bytes: bytes('blu') }]);
    expect(after).not.toBe(before);
  });

  it('does not depend on the order companions were read', async () => {
    const primary = bytes('mesh');
    const a = { path: 'a.bin', bytes: bytes('buffer') };
    const b = { path: 'b.png', bytes: bytes('image') };
    expect(await modelContentSha256(primary, [a, b])).toBe(await modelContentSha256(primary, [b, a]));
  });
});
