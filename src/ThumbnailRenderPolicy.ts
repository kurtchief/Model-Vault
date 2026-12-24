export function shouldRenderFilesystemWithSidecars(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return (
    ['obj', 'gltf', 'glb', 'fbx'].includes(format.toLowerCase()) &&
    archiveIndex === undefined &&
    visible
  );
}

/** Filesystem sidecar previews need their content digest before cache lookup. */
export function shouldReuseCachedThumbnail(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return !shouldRenderFilesystemWithSidecars(format, archiveIndex, visible);
}

/** Visible archive previews need the companion-aware main-thread loaders for sidecar formats. */
export function shouldUseThumbnailWorker(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return !(
    visible &&
    archiveIndex !== undefined &&
    ['obj', 'gltf', 'glb', 'fbx'].includes(format.toLowerCase())
  );
}
