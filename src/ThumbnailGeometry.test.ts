import { describe, expect, it } from 'vitest';
import { backgroundThumbnailSupported } from './ThumbnailGeometry';

describe('background thumbnail worker eligibility', () => {
  it('defers filesystem and archive OBJ previews to sidecar-aware on-demand rendering', () => {
    expect(backgroundThumbnailSupported('obj')).toBe(false);
    expect(backgroundThumbnailSupported('OBJ')).toBe(false);
  });

  it('retains worker-backed previews for supported mesh formats', () => {
    expect(backgroundThumbnailSupported('stl')).toBe(true);
    expect(backgroundThumbnailSupported('off')).toBe(true);
    expect(backgroundThumbnailSupported('PLY')).toBe(true);
    expect(backgroundThumbnailSupported('3mf')).toBe(true);
    expect(backgroundThumbnailSupported('amf')).toBe(true);
    expect(backgroundThumbnailSupported('glb')).toBe(true);
    expect(backgroundThumbnailSupported('gltf')).toBe(false);
    expect(backgroundThumbnailSupported('fbx')).toBe(false);
  });
});
