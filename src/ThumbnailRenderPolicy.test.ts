import { describe, expect, it } from 'vitest';
import {
  shouldRenderFilesystemObjWithCompanions,
  shouldReuseCachedThumbnail,
} from './ThumbnailRenderPolicy';

describe('filesystem OBJ thumbnail rendering', () => {
  it('uses companion-aware rendering for visible filesystem cards', () => {
    expect(shouldRenderFilesystemObjWithCompanions('obj', undefined, true)).toBe(true);
    expect(shouldRenderFilesystemObjWithCompanions('OBJ', undefined, true)).toBe(true);
  });

  it('never reuses geometry-only cache entries for visible filesystem OBJ cards', () => {
    expect(shouldReuseCachedThumbnail('obj', undefined, true)).toBe(false);
    expect(shouldReuseCachedThumbnail('OBJ', undefined, true)).toBe(false);
  });

  it('keeps background OBJ jobs on the worker path', () => {
    expect(shouldRenderFilesystemObjWithCompanions('obj', undefined, false)).toBe(false);
    expect(shouldReuseCachedThumbnail('obj', undefined, false)).toBe(true);
  });

  it('keeps archive members on their archive companion path', () => {
    expect(shouldRenderFilesystemObjWithCompanions('obj', 3, true)).toBe(false);
    expect(shouldReuseCachedThumbnail('obj', 3, true)).toBe(true);
  });

  it('does not affect other formats', () => {
    expect(shouldRenderFilesystemObjWithCompanions('stl', undefined, true)).toBe(false);
    expect(shouldReuseCachedThumbnail('stl', undefined, true)).toBe(true);
  });
});
