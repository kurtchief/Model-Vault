import {describe,it,expect} from 'vitest';
import {geometrySourceHash} from './GeometrySourceHash';

function bytes(value:string):ArrayBuffer{
 const encoded=new TextEncoder().encode(value);
 return encoded.buffer.slice(encoded.byteOffset,encoded.byteOffset+encoded.byteLength) as ArrayBuffer;
}

describe('geometry source content hash',()=>{
 it('matches the SHA-256 digest of the exact input bytes',async()=>{
  expect(await geometrySourceHash(bytes('abc'))).toBe('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
 });
 it('distinguishes different same-length file contents',async()=>{
  expect(await geometrySourceHash(bytes('content-AAA'))).not.toBe(await geometrySourceHash(bytes('content-BBB')));
 });
});
