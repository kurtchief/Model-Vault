export function thumbnailDescription(format: string): string {
  if (format.toLowerCase() === 'obj') {
    return 'OBJ geometry thumbnail. Referenced MTL materials and textures are omitted. Open the model viewer to see them when available.';
  }
  return 'Model geometry thumbnail.';
}
