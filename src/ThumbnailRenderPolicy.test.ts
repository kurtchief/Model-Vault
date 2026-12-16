import { describe, expect, it } from 'vitest';
import { shouldRenderFilesystemObjWithCompanions } from './ThumbnailRenderPolicy';

describe('filesystem OBJ thumbnail rendering', () => {
  it('uses companion-aware rendering for visible filesystem cards', () => {
    expect(shouldRenderFilesystemObjWithCompanions('obj', undefined, true)).toBe(true);
    expect(shouldRenderFilesystemObjWithCompanions('OBJ', undefined, true)).toBe(true);
  });

  it('keeps background OBJ jobs on the worker path', () => {
    expect(shouldRenderFilesystemObjWithCompanions('obj', undefined, false)).toBe(false);
  });

  it('keeps archive members on their archive companion path', () => {
    expect(shouldRenderFilesystemObjWithCompanions('obj', 3, true)).toBe(false);
  });

  it('does not affect other formats', () => {
    expect(shouldRenderFilesystemObjWithCompanions('stl', undefined, true)).toBe(false);
  });
});
