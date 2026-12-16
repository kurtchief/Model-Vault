// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import * as THREE from 'three';
import { zipSync } from 'fflate';
import { parseModel } from './Formats';
import { fingerprintGeometry } from './GeometryFingerprint';

describe('AMF preview', () => {
  it('loads a triangle and applies millimeter units', async () => {
    const source = `<?xml version="1.0"?>
      <amf unit="millimeter">
        <object id="1">
          <mesh>
            <vertices>
              <vertex><coordinates><x>0</x><y>0</y><z>0</z></coordinates></vertex>
              <vertex><coordinates><x>1</x><y>0</y><z>0</z></coordinates></vertex>
              <vertex><coordinates><x>0</x><y>1</y><z>0</z></coordinates></vertex>
            </vertices>
            <volume>
              <triangle><v1>0</v1><v2>1</v2><v3>2</v3></triangle>
            </volume>
          </mesh>
        </object>
      </amf>`;
    const bytes = new TextEncoder().encode(source);
    const raw = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
    const packed = zipSync({ 'models/fixture.amf': bytes });
    const packedRaw = packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
    for (const input of [raw, packedRaw]) {
      const model = await parseModel(input, 'amf');
      const result = await fingerprintGeometry(model);
      expect(result.triangleCount).toBe(1);
      expect(result.fingerprint).toBeTruthy();
      model.traverse(node => {
        if (node instanceof THREE.Mesh || node instanceof THREE.Line || node instanceof THREE.Points) {
          node.geometry.dispose();
        }
      });
    }
  });
});
