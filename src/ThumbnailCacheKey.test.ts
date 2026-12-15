import { describe, expect, it } from 'vitest';
import { thumbnailKey } from './ThumbnailCacheKey';

describe('archive thumbnail identity', () => {
  const model = { id: 1, format: 'stl', modified_at: 'same', size_bytes: 42, archiveIndex: 0 };
  it('changes when archive content changes even if metadata is identical', () => {
    expect(thumbnailKey({ ...model, archiveSourceHash: 'a'.repeat(64) }))
      .not.toBe(thumbnailKey({ ...model, archiveSourceHash: 'b'.repeat(64) }));
  });
  it('keeps different members separate', () => {
    expect(thumbnailKey({ ...model, archiveSourceHash: 'a'.repeat(64) }))
      .not.toBe(thumbnailKey({ ...model, archiveIndex: 1, archiveSourceHash: 'a'.repeat(64) }));
  });
});
