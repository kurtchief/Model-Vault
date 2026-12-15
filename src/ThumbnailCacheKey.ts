type ThumbnailIdentity = {
  id: number;
  format: string;
  modified_at: string | null;
  size_bytes: number | null;
  archiveIndex?: number;
  archiveSourceHash?: string | null;
};

export function thumbnailKey(model: ThumbnailIdentity): string {
  if (model.archiveIndex !== undefined && model.archiveSourceHash) {
    return JSON.stringify(['archive-v3', model.id, model.archiveSourceHash, model.format, model.archiveIndex]);
  }
  return JSON.stringify(['v2', model.id, model.format, model.modified_at, model.size_bytes, model.archiveIndex]);
}
