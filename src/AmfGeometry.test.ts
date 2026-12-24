import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { zipSync } from 'fflate';
import { parseAmfGeometry } from './AmfGeometry';
import { fingerprintGeometry } from './GeometryFingerprint';
import { parseModelForWorker } from './Formats';

const triangle = (unit = 'millimeter') => `<amf unit="${unit}"><object id="1"><mesh><vertices>
  <vertex><coordinates><x>0</x><y>0</y><z>0</z></coordinates></vertex>
  <vertex><coordinates><x>1</x><y>0</y><z>0</z></coordinates></vertex>
  <vertex><coordinates><x>0</x><y>1</y><z>0</z></coordinates></vertex>
  </vertices><volume><triangle><v1>0</v1><v2>1</v2><v3>2</v3></triangle></volume>
  </mesh></object></amf>`;

function buffer(value: string | Uint8Array): ArrayBuffer {
  const bytes = typeof value === 'string' ? new TextEncoder().encode(value) : value;
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
}

function firstMesh(group: THREE.Object3D): THREE.Mesh {
  const mesh = group.children[0]?.children[0];
  if (!(mesh instanceof THREE.Mesh)) throw Error('AMF fixture did not create a mesh');
  return mesh;
}

describe('bounded AMF worker geometry parser', () => {
  it('parses plain and ZIP-packaged AMF without DOMParser', async () => {
    const plain = parseAmfGeometry(buffer(triangle()));
    const zipped = zipSync({ '3D/fixture.amf': new TextEncoder().encode(triangle()) });
    const packed = parseAmfGeometry(buffer(zipped));
    const workerPath = await parseModelForWorker(buffer(triangle()), 'amf');
    expect(firstMesh(plain).geometry.getAttribute('position').count).toBe(3);
    expect(firstMesh(packed).geometry.index?.count).toBe(3);
    expect(firstMesh(workerPath).geometry.index?.count).toBe(3);
    expect((await fingerprintGeometry(packed)).triangleCount).toBe(1);
  });

  it('keeps cross-format geometry identity and applies AMF length units', async () => {
    const inches = parseAmfGeometry(buffer(triangle('inch')));
    const off = await parseModelForWorker(buffer('OFF\n3 1 0\n0 0 0\n25.4 0 0\n0 25.4 0\n3 0 1 2'), 'off');
    const [amfFingerprint, offFingerprint] = await Promise.all([
      fingerprintGeometry(inches), fingerprintGeometry(off),
    ]);
    expect(amfFingerprint.fingerprint).toBe(offFingerprint.fingerprint);
    expect(firstMesh(inches).geometry.getAttribute('position').getX(1)).toBeCloseTo(25.4);
  });

  it('rejects DTDs, malformed XML, incomplete vertices, and invalid indices', () => {
    expect(() => parseAmfGeometry(buffer('<!DOCTYPE amf><amf/>'))).toThrow('document types are not supported');
    expect(() => parseAmfGeometry(buffer('<amf><object>'))).toThrow('Invalid AMF XML');
    expect(() => parseAmfGeometry(buffer('<amf><object><mesh><vertices><vertex/></vertices></mesh></object></amf>'))).toThrow('missing coordinates');
    expect(() => parseAmfGeometry(buffer(triangle().replace('<v3>2</v3>', '<v3>8</v3>')))).toThrow('outside the vertex list');
    expect(() => parseAmfGeometry(buffer(triangle().replace('<x>1</x>', '<x>NaN</x>')))).toThrow('Invalid AMF x value');
  });

  it('enforces XML, vertex, triangle, and output-memory budgets', () => {
    const raw = buffer(triangle());
    expect(() => parseAmfGeometry(raw, { maxXmlBytes: 8 })).toThrow('AMF XML size limit');
    expect(() => parseAmfGeometry(raw, { maxVertices: 2 })).toThrow('vertex limit');
    expect(() => parseAmfGeometry(raw, { maxTriangles: 0 })).toThrow('triangle limit');
    expect(() => parseAmfGeometry(raw, { maxGeometryBytes: 1 })).toThrow('memory limit');
  });
});
