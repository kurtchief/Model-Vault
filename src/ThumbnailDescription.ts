export function thumbnailDescription(
  format: string,
  archiveMember = false,
  filesystemMaterials = false,
): string {
  if (format.toLowerCase() === 'obj') {
    if (archiveMember) {
      return 'Archive OBJ thumbnail. Supported referenced MTL materials and textures are loaded when available.';
    }
    if (filesystemMaterials) {
      return 'Filesystem OBJ thumbnail. Supported referenced MTL materials and textures are loaded for visible previews.';
    }
    return 'OBJ geometry thumbnail. Referenced MTL materials and textures are omitted. Open the model viewer to see them when available.';
  }
  return 'Model geometry thumbnail.';
}
