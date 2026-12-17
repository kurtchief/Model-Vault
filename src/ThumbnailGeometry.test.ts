import { describe, expect, it } from 'vitest';
import { backgroundThumbnailSupported } from './ThumbnailGeometry';

describe('background thumbnail worker eligibility', () => {
  it('supports geometry-only OBJ files in background workers', () => {
    expect(backgroundThumbnailSupported('obj')).toBe(true);
    expect(backgroundThumbnailSupported('OBJ')).toBe(true);
  });

  it('retains worker-backed previews for supported mesh formats', () => {
    expect(backgroundThumbnailSupported('stl')).toBe(true);
    expect(backgroundThumbnailSupported('off')).toBe(true);
    expect(backgroundThumbnailSupported('PLY')).toBe(true);
    expect(backgroundThumbnailSupported('3mf')).toBe(true);
    expect(backgroundThumbnailSupported('amf')).toBe(true);
    expect(backgroundThumbnailSupported('glb')).toBe(true);
    expect(backgroundThumbnailSupported('gltf')).toBe(true);
    expect(backgroundThumbnailSupported('fbx')).toBe(true);
  });
});
