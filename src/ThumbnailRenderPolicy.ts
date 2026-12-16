export function shouldRenderFilesystemObjWithCompanions(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return format.toLowerCase() === 'obj' && archiveIndex === undefined && visible;
}

/** Geometry-only cache entries cannot represent filesystem OBJ sidecars. */
export function shouldReuseCachedThumbnail(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return !shouldRenderFilesystemObjWithCompanions(format, archiveIndex, visible);
}
