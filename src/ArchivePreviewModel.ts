export type ArchivePreviewEntry = {
  index: number;
  name: string;
  size: number;
  source_sha256: string | null;
};

export type ArchivePreviewSource = {
  id: number;
  available: boolean;
  modified_at: string | null;
};

export function archiveMemberPreviewModel(
  source: ArchivePreviewSource,
  entry: ArchivePreviewEntry,
) {
  return {
    ...source,
    name: entry.name,
    format: entry.name.split('.').pop()?.toLowerCase() ?? '',
    size_bytes: entry.size,
    archiveIndex: entry.index,
    archiveSourceHash: entry.source_sha256,
  };
}
