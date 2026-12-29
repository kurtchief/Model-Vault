import { describe, expect, it } from 'vitest';
import { archiveMemberPreviewModel, archiveThumbnailPreviewFormat } from './ArchivePreviewModel';
import { thumbnailKey } from './ThumbnailCacheKey';

describe('archive member preview identity', () => {
  it('carries the indexed content digest into the thumbnail and viewer model', () => {
    const sourceHash = 'a'.repeat(64);
    const preview = archiveMemberPreviewModel(
      { id: 4, available: true, modified_at: 'unchanged' },
      { index: 3, name: 'Meshes/Part.STL', size: 128, source_sha256: sourceHash },
    );

    expect(preview).toMatchObject({
      id: 4,
      name: 'Meshes/Part.STL',
      format: 'stl',
      size_bytes: 128,
      archiveIndex: 3,
      archiveSourceHash: sourceHash,
    });
    expect(thumbnailKey(preview)).toBe(
      JSON.stringify(['archive-v3', 4, sourceHash, 'stl', 3]),
    );
  });

  it('changes identity when the same member index has changed archive bytes', () => {
    const source = { id: 4, available: true, modified_at: 'unchanged' };
    const entry = { index: 3, name: 'Part.stl', size: 128, source_sha256: 'a'.repeat(64) };
    const before = archiveMemberPreviewModel(source, entry);
    const after = archiveMemberPreviewModel(source, { ...entry, source_sha256: 'b'.repeat(64) });

    expect(thumbnailKey(after)).not.toBe(thumbnailKey(before));
  });

  it('includes sidecar-aware glTF and FBX members in archive thumbnail previews', () => {
    expect(archiveThumbnailPreviewFormat('gltf')).toBe(true);
    expect(archiveThumbnailPreviewFormat('fbx')).toBe(true);
    expect(archiveThumbnailPreviewFormat('GLTF')).toBe(true);
  });

  it('keeps CAD formats out of automatic archive thumbnails', () => {
    expect(archiveThumbnailPreviewFormat('step')).toBe(false);
    expect(archiveThumbnailPreviewFormat('iges')).toBe(false);
  });
});
