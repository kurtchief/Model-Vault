import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { zipSync } from 'fflate';
import { parseThreeMfGeometry } from './ThreeMfGeometry';
import { parseModelForWorker } from './Formats';
import { fingerprintGeometry } from './GeometryFingerprint';

const triangleModel = `<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
 <resources><object id="1" type="model"><mesh><vertices>
  <vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/>
 </vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object></resources>
 <build><item objectid="1"/></build></model>`;
const relationships = `<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>`;
const contentTypes = `<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>`;

function packageModel(model: string, rels = relationships): ArrayBuffer {
  const packed = zipSync({
    '[Content_Types].xml': new TextEncoder().encode(contentTypes),
    '_rels/.rels': new TextEncoder().encode(rels),
    '3D/3dmodel.model': new TextEncoder().encode(model),
  });
  return packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
}

function firstMesh(group: THREE.Object3D): THREE.Mesh {
  let found: THREE.Mesh | undefined;
  group.traverse(object => { if (!found && object instanceof THREE.Mesh) found = object; });
  if (!found) throw Error('3MF fixture did not create a mesh');
  return found;
}

describe('bounded 3MF worker geometry parser', () => {
  it('parses a 3MF mesh without DOMParser and preserves cross-format identity', async () => {
    const raw = packageModel(triangleModel);
    const geometry = parseThreeMfGeometry(raw);
    const workerPath = await parseModelForWorker(raw, '3mf');
    const off = await parseModelForWorker(buffer('OFF\n3 1 0\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2'), 'off');
    const [threeMfFingerprint, offFingerprint] = await Promise.all([
      fingerprintGeometry(workerPath), fingerprintGeometry(off),
    ]);
    expect(firstMesh(geometry).geometry.index?.count).toBe(3);
    expect(threeMfFingerprint.fingerprint).toBe(offFingerprint.fingerprint);
  });

  it('resolves component and build transforms', () => {
    const model = triangleModel.replace(
      '</resources>\n <build><item objectid="1"/></build>',
      '<object id="2"><components><component objectid="1" transform="1 0 0 0 1 0 0 0 1 5 0 0"/></components></object></resources>\n <build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 2 0 0"/></build>',
    );
    const parsed = parseThreeMfGeometry(packageModel(model));
    parsed.updateMatrixWorld(true);
    const bounds = new THREE.Box3().setFromObject(parsed);
    expect(bounds.min.x).toBeCloseTo(7);
    expect(bounds.max.x).toBeCloseTo(8);
  });

  it('rejects malformed XML, invalid geometry, DTDs and oversized output', () => {
    expect(() => parseThreeMfGeometry(packageModel('<!DOCTYPE model><model/>'))).toThrow('document types are not supported');
    expect(() => parseThreeMfGeometry(packageModel('<model><resources>'))).toThrow('Invalid 3MF model XML');
    expect(() => parseThreeMfGeometry(packageModel(triangleModel.replace('v3="2"', 'v3="9"')))).toThrow('outside the vertex list');
    expect(() => parseThreeMfGeometry(packageModel(triangleModel, relationships.replace('/3D/3dmodel.model', '/3D/../3dmodel.model')))).toThrow('Unsafe 3MF model relationship path');
    expect(() => parseThreeMfGeometry(new ArrayBuffer(0))).toThrow('3MF source size limit');
    expect(() => parseThreeMfGeometry(packageModel(triangleModel), { maxGeometryBytes: 1 })).toThrow('geometry memory limit');
    expect(() => parseThreeMfGeometry(packageModel(triangleModel), { maxInstances: 0 })).toThrow('instance limit');
  });

  it('rejects cyclic and missing component references', () => {
    const cyclic = triangleModel.replace(
      '</resources>\n <build>',
      '<object id="2"><components><component objectid="2"/></components></object></resources>\n <build>',
    ).replace('<item objectid="1"/>', '<item objectid="2"/>');
    expect(() => parseThreeMfGeometry(packageModel(cyclic))).toThrow('component cycle');
    const missing = triangleModel.replace('<item objectid="1"/>', '<item objectid="99"/>');
    expect(() => parseThreeMfGeometry(packageModel(missing))).toThrow('unknown object');
  });
});

function buffer(value: string): ArrayBuffer {
  const bytes = new TextEncoder().encode(value);
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
}
