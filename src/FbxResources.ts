import { companionPath } from './ObjMaterials';

export type FbxTexture = { loaderName: string; relative: string };
export class DeferredFbxThumbnailError extends Error {
  constructor() {
    super('FBX background thumbnail deferred because external textures require a visible preview');
    this.name = 'DeferredFbxThumbnailError';
  }
}
const decoder = new TextDecoder();
const imageExtension = /\.(?:png|jpe?g|webp|bmp)$/i;

// FBXLoader uses the last backslash-separated component for external images.
// Retain the original relative path for the native, restricted file reader.
export function fbxTextures(raw: ArrayBuffer, includeUnsupported = false): FbxTexture[] {
  const bytes = new Uint8Array(raw);
  const signature = 'Kaydara FBX Binary  \0\x1a\0';
  const binary = bytes.length >= 27 && decoder.decode(bytes.subarray(0, 23)) === signature;
  const references: string[] = [];
  if (binary) {
    const view = new DataView(raw);
    const wide = view.getUint32(23, true) >= 7500;
    const width = wide ? 8 : 4, header = width * 3 + 1;
    const number = (offset: number) => {
      if (offset + width > bytes.length) throw Error('Invalid FBX node');
      const n = wide ? Number(view.getBigUint64(offset, true)) : view.getUint32(offset, true);
      if (!Number.isSafeInteger(n)) throw Error('Invalid FBX offset');
      return n;
    };
    let nodes = 0;
    const walk = (start: number, limit: number, parent: string, depth: number) => {
      if (depth > 8) throw Error('FBX nesting limit exceeded');
      let offset = start;
      while (offset + header <= limit) {
        const end = number(offset);
        if (!end) break;
        const propertyBytes = number(offset + width * 2);
        const nameLength = bytes[offset + width * 3];
        const nameStart = offset + header, propertyStart = nameStart + nameLength;
        const children = propertyStart + propertyBytes;
        if (end <= offset || end > limit || children > end) throw Error('Invalid FBX node bounds');
        const name = decoder.decode(bytes.subarray(nameStart, propertyStart));
        if (++nodes > 100000) throw Error('FBX node limit exceeded');
        if (parent === 'Video' && ['RelativeFilename', 'Filename', 'Content'].includes(name)) {
          const type = String.fromCharCode(bytes[propertyStart] ?? 0);
          if ((type === 'S' || type === 'R') && propertyBytes >= 5) {
            const size = view.getUint32(propertyStart + 1, true);
            if (size > propertyBytes - 5) throw Error('Invalid FBX property');
            if (name === 'Content' && size) video.embedded = true;
            else if ((name === 'RelativeFilename' || name === 'Filename') && type === 'S') {
              video[name] = decoder.decode(bytes.subarray(propertyStart + 5, propertyStart + 5 + size));
            }
          }
        } else if (parent === 'Objects' && name === 'Video') {
          const previous = video;
          video = {};
          walk(children, end, 'Video', depth + 1);
          if (!video.embedded) references.push(video.RelativeFilename || video.Filename || '');
          video = previous;
        } else if (!parent && name === 'Objects') {
          walk(children, end, 'Objects', depth + 1);
        }
        offset = end;
      }
    };
    let video: { RelativeFilename?: string; Filename?: string; embedded?: boolean } = {};
    walk(27, bytes.length, '', 0);
  } else {
    const text = decoder.decode(bytes);
    // Video blocks can contain nested property blocks. Track braces outside
    // quoted strings so embedded content is kept with its own video.
    const start = /^\s*Video\s*:[^\r\n]*\{/gm;
    let match: RegExpExecArray | null;
    while ((match = start.exec(text))) {
      let depth = 1, quoted = false, end = start.lastIndex;
      for (; end < text.length && depth; end++) {
        const char = text[end];
        if (char === '"' && text[end - 1] !== '\\') quoted = !quoted;
        if (!quoted) { if (char === '{') depth++; else if (char === '}') depth--; }
      }
      if (depth) throw Error('Invalid FBX video block');
      const block = text.slice(start.lastIndex, end - 1);
      if (!/\bContent\s*:\s*,?\s*"[^"]+"/.test(block)) {
        const relative = /\bRelativeFilename\s*:\s*"([^"]*)"/i.exec(block)?.[1];
        const filename = /\bFilename\s*:\s*"([^"]*)"/i.exec(block)?.[1];
        references.push(relative || filename || '');
      }
      start.lastIndex = end;
    }
  }
  const result = new Map<string, string>();
  for (const reference of references) {
    if (!reference || (!includeUnsupported && !imageExtension.test(reference))) continue;
    const relative = companionPath('', reference);
    const loaderName = reference.split('\\').pop()!;
    const old = result.get(loaderName);
    if (old && old !== relative) throw Error('Ambiguous FBX texture names');
    result.set(loaderName, relative);
    if (result.size > 128) throw Error('FBX texture count limit exceeded');
  }
  return [...result].map(([loaderName, relative]) => ({ loaderName, relative }));
}
