import { describe, expect, it } from 'vitest';
import { thumbnailDescription } from './ThumbnailDescription';

describe('thumbnail descriptions', () => {
  it('describes companion-aware filesystem OBJ thumbnails', () => {
    expect(thumbnailDescription('OBJ', false, true)).toContain('MTL materials and textures are loaded for visible previews');
  });

  it('discloses omitted sidecars when only the geometry worker is used', () => {
    expect(thumbnailDescription('OBJ')).toContain('MTL materials and textures are omitted');
    expect(thumbnailDescription('obj')).toContain('Open the model viewer');
  });

  it('describes material-aware archive OBJ thumbnails', () => {
    expect(thumbnailDescription('OBJ', true)).toContain('Supported referenced MTL materials and textures are loaded');
  });

  it('describes other generated previews as geometry thumbnails', () => {
    expect(thumbnailDescription('stl')).toBe('Model geometry thumbnail.');
  });
});
