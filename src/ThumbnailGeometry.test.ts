import { describe, expect, it } from 'vitest';
import { backgroundThumbnailSupported } from './ThumbnailGeometry';

describe('background thumbnail worker eligibility', () => {
  it('defers filesystem and archive OBJ previews to sidecar-aware on-demand rendering', () => {
    expect(backgroundThumbnailSupported('obj')).toBe(false);
    expect(backgroundThumbnailSupported('OBJ')).toBe(false);
  });

  it('retains worker-backed previews for supported non-XML formats', () => {
    expect(backgroundThumbnailSupported('stl')).toBe(true);
    expect(backgroundThumbnailSupported('off')).toBe(true);
    expect(backgroundThumbnailSupported('PLY')).toBe(true);
  });

  it('defers DOMParser-dependent AMF loading from the parser worker', () => {
    expect(backgroundThumbnailSupported('amf')).toBe(false);
  });
});
