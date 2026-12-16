import { describe, expect, it } from 'vitest';
import { archiveBackgroundThumbnailKey, thumbnailKey } from './ThumbnailCacheKey';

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

describe('filesystem thumbnail identity', () => {
  const model = { id: 7, location_id: 12, thumbnail_revision: 3, format: 'stl', modified_at: 'same', size_bytes: 42 };
  it('matches the revision-aware backend key shape', () => {
    expect(thumbnailKey(model)).toBe(JSON.stringify(['filesystem-v3', 12, 7, 'stl', 'same', 42, 3]));
  });
  it('changes after content invalidation advances the location revision', () => {
    expect(thumbnailKey(model)).not.toBe(thumbnailKey({ ...model, thumbnail_revision: 4 }));
  });
});

describe('archive background retry identity', () => {
  it('changes when same-metadata archive content changes', () => {
    const before = archiveBackgroundThumbnailKey(14, 3, 'zip', 'a'.repeat(64));
    const after = archiveBackgroundThumbnailKey(14, 3, 'zip', 'b'.repeat(64));
    expect(before).toBe(JSON.stringify(['archive-background-v3', 14, 3, 'zip', 'a'.repeat(64)]));
    expect(after).not.toBe(before);
  });
});
