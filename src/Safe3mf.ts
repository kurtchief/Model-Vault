import { unzipSync } from 'fflate';

const maxExpandedBytes = 128 * 1024 * 1024;
const maxSourceBytes = 64 * 1024 * 1024;
const maxEntries = 4096;
const maxModelXmlBytes = 64 * 1024 * 1024;
const maxRelationshipXmlBytes = 1024 * 1024;
export const MAX_3MF_METADATA_XML_BYTES = 8 * 1024 * 1024;
const doctypeMarker = [60, 33, 68, 79, 67, 84, 89, 80, 69];

// ThreeMFLoader expands the package itself. Inspect ZIP metadata first so
// malformed or highly-compressed packages cannot expand without a bound in any
// preview or analysis path.
export function validate3mfArchive(
  raw: ArrayBuffer,
  expandedLimit = maxExpandedBytes,
  entryLimit = maxEntries,
): void {
  if (raw.byteLength === 0 || raw.byteLength > maxSourceBytes) {
    throw Error('3MF source size limit exceeded');
  }
  let entries = 0;
  let expanded = 0;
  let hasRelationships = false;
  let hasModel = false;
  unzipSync(new Uint8Array(raw), {
    filter: file => {
      entries++;
      if (entries > entryLimit) throw Error('3MF archive entry limit exceeded');
      if (!Number.isSafeInteger(file.originalSize) || file.originalSize < 0) {
        throw Error('Invalid 3MF entry size');
      }
      expanded += file.originalSize;
      if (expanded > expandedLimit) throw Error('3MF expanded size limit exceeded');
      hasRelationships ||= /_rels\/.rels$/i.test(file.name);
      hasModel ||= /^3D\/.*\.model$/i.test(file.name);
      return false;
    },
  });
  if (entries === 0) throw Error('Empty 3MF archive');
  if (!hasRelationships || !hasModel) {
    throw Error('3MF archive is missing its model or relationship part');
  }
}

function containsDoctype(bytes: Uint8Array): boolean {
  for (
    let start = bytes.indexOf(doctypeMarker[0]);
    start >= 0 && start <= bytes.length - doctypeMarker.length;
    start = bytes.indexOf(doctypeMarker[0], start + 1)
  ) {
    let matches = true;
    for (let offset = 1; offset < doctypeMarker.length; offset++) {
      const byte = bytes[start + offset];
      const uppercase = byte >= 97 && byte <= 122 ? byte - 32 : byte;
      if (uppercase !== doctypeMarker[offset]) {
        matches = false;
        break;
      }
    }
    if (matches) return true;
  }
  return false;
}

/** Validate the XML parts parsed by ThreeMFLoader and return the bounded main model bytes. */
export function validate3mfXmlParts(
  raw: ArrayBuffer,
  canonicalModelLimit = maxModelXmlBytes,
): Uint8Array | undefined {
  validate3mfArchive(raw);
  let canonicalModelCount = 0;
  const parts = unzipSync(new Uint8Array(raw), {
    filter: file => {
      const modelPart = /^3D\/.*\.model$/i.test(file.name);
      const relationshipPart = /(?:^|\/)_rels\/.*\.rels$/i.test(file.name);
      if (modelPart) {
        if (file.name.toLowerCase() === '3d/3dmodel.model' && ++canonicalModelCount > 1) {
          throw Error('Duplicate 3MF model metadata part');
        }
        const limit = file.name.toLowerCase() === '3d/3dmodel.model'
          ? canonicalModelLimit
          : maxModelXmlBytes;
        if (file.originalSize > limit) {
          if (file.name.toLowerCase() === '3d/3dmodel.model' && canonicalModelLimit < maxModelXmlBytes) {
            throw Error('3MF metadata size limit exceeded');
          }
          throw Error('3MF model XML size limit exceeded');
        }
        return true;
      }
      if (relationshipPart) {
        if (file.originalSize > maxRelationshipXmlBytes) {
          throw Error('3MF relationship XML size limit exceeded');
        }
        return true;
      }
      return false;
    },
  });
  let canonicalModel: Uint8Array | undefined;
  for (const [name, content] of Object.entries(parts)) {
    if (containsDoctype(content)) {
      throw Error('3MF document type declarations are not supported');
    }
    if (name.toLowerCase() === '3d/3dmodel.model') canonicalModel = content;
  }
  return canonicalModel;
}
