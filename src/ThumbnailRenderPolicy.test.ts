import { describe, expect, it } from 'vitest';
import {
  shouldRenderFilesystemWithSidecars,
  shouldReuseCachedThumbnail,
  shouldUseThumbnailWorker,
} from './ThumbnailRenderPolicy';

describe('filesystem sidecar thumbnail rendering', () => {
  it('renders sidecar-backed visible filesystem formats on demand', () => {
    for (const format of ['obj', 'gltf', 'glb', 'fbx']) {
      expect(shouldRenderFilesystemWithSidecars(format, undefined, true)).toBe(true);
      expect(shouldRenderFilesystemWithSidecars(format.toUpperCase(), undefined, true)).toBe(true);
    }
  });

  it('requires loaded companion bytes before looking up a filesystem sidecar cache entry', () => {
    for (const format of ['obj', 'gltf', 'glb', 'fbx']) {
      expect(shouldReuseCachedThumbnail(format, undefined, true)).toBe(false);
    }
  });

  it('allows geometry-only background jobs to use their own cache key', () => {
    for (const format of ['obj', 'gltf', 'glb', 'fbx']) {
      expect(shouldRenderFilesystemWithSidecars(format, undefined, false)).toBe(false);
      expect(shouldReuseCachedThumbnail(format, undefined, false)).toBe(true);
    }
  });

  it('keeps archive members on their content-addressed archive path', () => {
    for (const format of ['obj', 'gltf', 'glb', 'fbx']) {
      expect(shouldRenderFilesystemWithSidecars(format, 3, true)).toBe(false);
      expect(shouldReuseCachedThumbnail(format, 3, true)).toBe(true);
    }
  });

  it('uses companion-aware visible loaders for archived sidecar formats', () => {
    for (const format of ['obj', 'gltf', 'glb', 'fbx']) {
      expect(shouldUseThumbnailWorker(format, 3, true)).toBe(false);
      expect(shouldUseThumbnailWorker(format, 3, false)).toBe(true);
    }
    expect(shouldUseThumbnailWorker('obj', undefined, true)).toBe(true);
  });

  it('does not affect other formats', () => {
    expect(shouldRenderFilesystemWithSidecars('stl', undefined, true)).toBe(false);
    expect(shouldReuseCachedThumbnail('stl', undefined, true)).toBe(true);
  });
});
