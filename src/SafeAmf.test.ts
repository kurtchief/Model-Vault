import { describe, expect, it } from 'vitest';
import { zipSync } from 'fflate';
import { prepareAmfData } from './SafeAmf';

const xml = new TextEncoder().encode('<amf><object id="1"/></amf>');
function buffer(bytes: Uint8Array): ArrayBuffer {
  return bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
}

describe('bounded AMF input preparation', () => {
  it('keeps plain XML and extracts the single AMF document from a ZIP package', () => {
    const plain = buffer(xml);
    expect(prepareAmfData(plain)).toEqual(plain);
    const archive = zipSync({ 'models/fixture.amf': xml, 'metadata.txt': new TextEncoder().encode('fixture') });
    expect(new TextDecoder().decode(prepareAmfData(buffer(archive)))).toBe(new TextDecoder().decode(xml));
  });

  it('rejects a missing or ambiguous model entry', () => {
    const missing = zipSync({ 'metadata.txt': new TextEncoder().encode('fixture') });
    expect(() => prepareAmfData(buffer(missing))).toThrow('missing its model file');
    const multiple = zipSync({ 'one.amf': xml, 'two.amf': xml });
    expect(() => prepareAmfData(buffer(multiple))).toThrow('multiple model files');
  });

  it('bounds expanded content and ZIP entry counts before returning model bytes', () => {
    const archive = zipSync({ 'model.amf': xml, 'extra.txt': new Uint8Array(32) });
    expect(() => prepareAmfData(buffer(archive), 16)).toThrow('expanded size limit');
    expect(() => prepareAmfData(buffer(archive), 1024, 1)).toThrow('entry limit');
  });

  it('rejects malformed ZIP data and document type declarations', () => {
    const malformed = buffer(new Uint8Array([0x50, 0x4b, 0x03, 0x04]));
    expect(() => prepareAmfData(malformed)).toThrow();
    const doctype = new TextEncoder().encode('<!DOCTYPE amf SYSTEM "file:///unused"><amf/>');
    expect(() => prepareAmfData(buffer(doctype))).toThrow('document types are not supported');
  });
});
