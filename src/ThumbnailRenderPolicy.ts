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

/** Cached previews cannot represent mutable filesystem sidecar contents. */
export function shouldReuseCachedThumbnail(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return !shouldRenderFilesystemWithSidecars(format, archiveIndex, visible);
}
