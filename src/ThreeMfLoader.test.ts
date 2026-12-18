// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { zipSync } from 'fflate';
import { parseModel } from './Formats';
import { fingerprintGeometry } from './GeometryFingerprint';

describe('3MF preview', () => {
  it('rejects packages that omit required model or relationship parts before loader parsing', async () => {
    const packed = zipSync({ '3D/3dmodel.model': new TextEncoder().encode('<model/>') });
    const raw = packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
    await expect(parseModel(raw, '3mf')).rejects.toThrow('3MF archive is missing its model or relationship part');
  });

  it.each(['3D/3dmodel.model', '3D/_rels/3dmodel.model.rels', '_rels/.rels'])('rejects document types in %s before ThreeMFLoader parsing', async part => {
    const encode = (value: string) => new TextEncoder().encode(value);
    const entries: Record<string, Uint8Array> = {
      '_rels/.rels': encode('<Relationships/>'),
      '3D/3dmodel.model': encode('<model unit="millimeter"/>'),
    };
    entries[part] = encode(`<!DOCTYPE model [<!ENTITY payload "bounded">]><model unit="millimeter"/>`);
    const packed = zipSync(entries);
    const raw = packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
    await expect(parseModel(raw, '3mf')).rejects.toThrow('3MF document type declarations are not supported');
  });

  it('loads the same triangle as an OFF file', async () => {
    const encode = (value: string) => new TextEncoder().encode(value);
    const model = '<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><object id="1" type="model"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object></resources><build><item objectid="1"/></build></model>';
    const packed = zipSync({
      '[Content_Types].xml': encode('<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'),
      '_rels/.rels': encode('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'),
      '3D/3dmodel.model': encode(model),
    });
    const raw = packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
    const offBytes = encode('OFF\n3 1 0\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2');
    const offRaw = offBytes.buffer.slice(offBytes.byteOffset, offBytes.byteOffset + offBytes.byteLength) as ArrayBuffer;
    const [threeMf, off] = await Promise.all([parseModel(raw, '3mf'), parseModel(offRaw, 'off')]);
    const [a, b] = await Promise.all([fingerprintGeometry(threeMf), fingerprintGeometry(off)]);
    expect(a.triangleCount).toBe(1);
    expect(a.fingerprint).toBe(b.fingerprint);
  });
});
