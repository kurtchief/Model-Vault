type ThumbnailIdentity = {
  id: number;
  format: string;
  modified_at: string | null;
  size_bytes: number | null;
  location_id?: number;
  thumbnail_revision?: number;
  contentSha256?: string;
  archiveIndex?: number;
  archiveSourceHash?: string | null;
};

export function thumbnailKey(model: ThumbnailIdentity): string {
  if (model.archiveIndex !== undefined && model.archiveSourceHash) {
    return JSON.stringify(['archive-v3', model.id, model.archiveSourceHash, model.format, model.archiveIndex]);
  }
  if (model.archiveIndex === undefined && model.location_id !== undefined && model.thumbnail_revision !== undefined &&
      model.contentSha256 && /^[a-f0-9]{64}$/i.test(model.contentSha256)) {
    return JSON.stringify(['filesystem-content-v1', model.location_id, model.id, model.format, model.thumbnail_revision, model.contentSha256.toLowerCase()]);
  }
  if (model.archiveIndex === undefined && model.location_id !== undefined && model.thumbnail_revision !== undefined) {
    return JSON.stringify(['filesystem-v3', model.location_id, model.id, model.format, model.modified_at, model.size_bytes, model.thumbnail_revision]);
  }
  return JSON.stringify(['v2', model.id, model.format, model.modified_at, model.size_bytes, model.archiveIndex]);
}

export function archiveBackgroundThumbnailKey(
  locationId: number,
  assetId: number,
  format: string,
  sourceSha256: string,
): string {
  return JSON.stringify(['archive-background-v3', locationId, assetId, format, sourceSha256]);
}
