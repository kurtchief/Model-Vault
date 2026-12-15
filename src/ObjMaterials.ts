import * as THREE from 'three';
import { OBJLoader } from 'three/addons/loaders/OBJLoader.js';
import { MTLLoader } from 'three/addons/loaders/MTLLoader.js';

const textureKeys = new Set(['map_kd', 'map_ks', 'map_ke', 'norm', 'map_bump', 'bump', 'map_d']);
const imageTypes: Record<string, string> = {
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', bmp: 'image/bmp',
};

// Resolve paths within the model folder. The native reader independently checks
// the resolved path and rejects links and reparse points.
export function companionPath(directory: string, reference: string): string {
  const value = reference.trim().replace(/\\/g, '/');
  if (!value || /^[\/:]|[?:#\u0000-\u001f]/.test(value)) throw Error('Unsafe model companion path');
  const parts = directory.split('/').filter(Boolean);
  for (const part of value.split('/')) {
    if (!part || part === '.') continue;
    if (part === '..') {
      if (!parts.length) throw Error('Model companion escapes model folder');
      parts.pop();
    } else parts.push(part);
  }
  if (!parts.length) throw Error('Invalid OBJ companion path');
  return parts.join('/');
}

export async function parseObjWithMaterials(
  source: string, read: (path: string) => Promise<ArrayBuffer>,
): Promise<THREE.Object3D> {
  const libraries = [...source.matchAll(/^\s*mtllib\s+([^\r\n]+)$/gim)].map(m => m[1].trim());
  if (!libraries.length) return new OBJLoader().parse(source);
  if (libraries.length > 8) throw Error('OBJ material library limit exceeded');
  const urls = new Map<string, string>();
  let total = 0;
  const get = async (path: string) => {
    const bytes = await read(path);
    total += bytes.byteLength;
    if (total > 128 * 1024 * 1024) throw Error('OBJ companion budget exceeded');
    return bytes;
  };
  const manager = new THREE.LoadingManager().setURLModifier(url => {
    const mapped = urls.get(url);
    if (!mapped) throw Error('Unapproved OBJ texture');
    return mapped;
  });
  const creators: MTLLoader.MaterialCreator[] = [];
  try {
    for (const library of libraries) {
      const path = companionPath('', library);
      const directory = path.includes('/') ? path.slice(0, path.lastIndexOf('/') + 1) : '';
      const material = new MTLLoader(manager).parse(new TextDecoder().decode(await get(path)), directory);
      for (const info of Object.values(material.materialsInfo)) {
        for (const [key, value] of Object.entries(info)) {
          if (!textureKeys.has(key) || typeof value !== 'string') continue;
          const reference = material.getTextureParams(value, {}).url;
          const resolved = companionPath(directory, reference);
          const lookup = directory + reference;
          if (urls.has(lookup)) continue;
          if (urls.size >= 128) throw Error('OBJ texture count limit exceeded');
          const extension = resolved.split('.').pop()?.toLowerCase() ?? '';
          const mime = imageTypes[extension];
          if (!mime) throw Error('Unsupported OBJ texture type');
          urls.set(lookup, URL.createObjectURL(new Blob([await get(resolved)], { type: mime })));
        }
      }
      creators.push(material);
    }
    // Material creation starts image loading. Keep object URLs alive until
    // the loading manager has finished all image requests.
    let started = false;
    let failed = false;
    let finish: (() => void) | undefined;
    const loaded = new Promise<void>(resolve => { finish = resolve; });
    manager.onStart = () => { started = true; };
    manager.onError = () => { failed = true; };
    manager.onLoad = () => finish?.();
    for (const creator of creators) creator.preload();
    const materialLookup = {
      create: (name: string) => {
        const creator = creators.find(c => Object.hasOwn(c.materialsInfo, name));
        return creator?.create(name);
      },
    };
    const loader = new OBJLoader().setMaterials(materialLookup as MTLLoader.MaterialCreator);
    const object = loader.parse(source);
    if (started) {
      let timer: ReturnType<typeof setTimeout> | undefined;
      try {
        await Promise.race([loaded, new Promise<never>((_, reject) => {
          timer = setTimeout(() => reject(Error('OBJ texture loading timed out')), 30000);
        })]);
      } finally { if (timer) clearTimeout(timer); }
    }
    if (failed) throw Error('OBJ texture loading failed');
    return object;
  } finally {
    for (const url of urls.values()) URL.revokeObjectURL(url);
  }
}
