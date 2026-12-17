import { unzipSync } from 'fflate';

const maxSourceBytes = 64 * 1024 * 1024;
const maxExpandedBytes = 128 * 1024 * 1024;
const maxEntries = 4096;

/** Validate ZIP-backed AMF bounds before Three.js expands the package. */
export function prepareAmfData(raw: ArrayBuffer, expandedLimit = maxExpandedBytes, entryLimit = maxEntries): ArrayBuffer {
  if (raw.byteLength === 0 || raw.byteLength > maxSourceBytes) throw Error('AMF source size limit exceeded');

  let xml = new Uint8Array(raw);
  if (xml[0] === 0x50 && xml[1] === 0x4b) {
    let entries = 0;
    let expanded = 0;
    let amfName: string | undefined;
    const files = unzipSync(xml, {
      filter(file) {
        entries++;
        if (entries > entryLimit) throw Error('AMF archive entry limit exceeded');
        if (!Number.isSafeInteger(file.originalSize) || file.originalSize < 0) throw Error('Invalid AMF archive entry size');
        expanded += file.originalSize;
        if (expanded > expandedLimit) throw Error('AMF expanded size limit exceeded');
        if (!file.name.toLowerCase().endsWith('.amf')) return false;
        if (amfName) throw Error('AMF archive contains multiple model files');
        amfName = file.name;
        return true;
      },
    });
    if (entries === 0) throw Error('Empty AMF archive');
    if (!amfName || !files[amfName]) throw Error('AMF archive is missing its model file');
    xml = files[amfName];
  }

  if (containsDocumentType(xml)) throw Error('AMF document types are not supported');
  return xml.buffer.slice(xml.byteOffset, xml.byteOffset + xml.byteLength) as ArrayBuffer;
}

function containsDocumentType(xml: Uint8Array): boolean {
  const signature = [0x3c, 0x21, 0x44, 0x4f, 0x43, 0x54, 0x59, 0x50, 0x45];
  for (let offset = 0; offset <= xml.length - signature.length; offset++) {
    let matches = true;
    for (let index = 0; index < signature.length; index++) {
      let value = xml[offset + index];
      if (value >= 0x61 && value <= 0x7a) value -= 0x20;
      if (value !== signature[index]) {
        matches = false;
        break;
      }
    }
    if (matches) {
      const next = xml[offset + signature.length];
      if (next === 0x3e || next === 0x09 || next === 0x0a || next === 0x0d || next === 0x20) return true;
    }
  }
  return false;
}
