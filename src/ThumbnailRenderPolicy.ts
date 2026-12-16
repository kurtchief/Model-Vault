export function shouldRenderFilesystemObjWithCompanions(
  format: string,
  archiveIndex: number | undefined,
  visible: boolean,
): boolean {
  return format.toLowerCase() === 'obj' && archiveIndex === undefined && visible;
}
