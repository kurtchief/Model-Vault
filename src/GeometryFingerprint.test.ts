import {describe,it,expect} from 'vitest';
import * as THREE from 'three';
import {fingerprintGeometry,geometryAlgorithm,geometrySimilarityScore} from './GeometryFingerprint';
import {parseModel} from './Formats';
import {zipSync} from 'fflate';
import {validate3mfArchive} from './Safe3mf';

function overlap(a:number[],b:number[]){
 const edgesA=a.slice(0,32),edgesB=b.slice(0,32);
 const sumA=edgesA.reduce((sum,value)=>sum+value,0),sumB=edgesB.reduce((sum,value)=>sum+value,0);
 return edgesA.reduce((sum,value,index)=>sum+Math.min(value/sumA,edgesB[index]/sumB),0);
}
function buffer(text:string):ArrayBuffer{
 const bytes=new TextEncoder().encode(text);
 return bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength) as ArrayBuffer;
}

describe('geometry candidate fingerprint',()=>{
 it('ignores rigid transformations and uniform scale',async()=>{
 const a=new THREE.Mesh(new THREE.BoxGeometry(2,3,4));const b=a.clone();
 b.rotation.set(.3,.7,1.2);b.position.set(10,-4,7);b.scale.setScalar(3);
 const x=await fingerprintGeometry(a),y=await fingerprintGeometry(b);
 expect(x.algorithm).toBe(geometryAlgorithm);expect(y.algorithm).toBe(geometryAlgorithm);
  expect(x.descriptor.every(value=>value>=0&&value<=1)).toBe(true);
 expect(x.fingerprint).toBe(y.fingerprint);expect(x.triangleCount).toBe(12);
  expect(geometrySimilarityScore(x.descriptor,y.descriptor)).toBeCloseTo(1,12);
  const distant=a.clone();distant.position.set(1e9,-1e9,1e9);
  const far=await fingerprintGeometry(distant);
  expect(far.fingerprint).toBe(x.fingerprint);
  expect(geometrySimilarityScore(x.descriptor,far.descriptor)).toBeCloseTo(1,10);
 });
 it('can share an approximate signature with a mirrored model',async()=>{
  const original=new THREE.Mesh(new THREE.BoxGeometry(2,3,4));
  const mirrored=original.clone();mirrored.scale.x=-1;
  const a=await fingerprintGeometry(original),b=await fingerprintGeometry(mirrored);
  // Edge lengths are reflection-invariant. Exact file hashes are handled separately.
  expect(b.fingerprint).toBe(a.fingerprint);
  expect(geometrySimilarityScore(a.descriptor,b.descriptor)).toBeCloseTo(1,12);
 });
 it('uses component spacing to screen a repeated-shape hard negative',async()=>{
  const assembly=(spacing:number)=>{
   const root=new THREE.Group();
   for(const x of [-spacing/2,spacing/2]){const part=new THREE.Mesh(new THREE.BoxGeometry(2,2,2));part.position.x=x;root.add(part)}
   return root;
  };
  const compact=await fingerprintGeometry(assembly(2));
  const spread=await fingerprintGeometry(assembly(2.1));
  const score=geometrySimilarityScore(compact.descriptor,spread.descriptor)!;
  // The exact edge signature intentionally ignores layout, while surface moments include it.
  expect(compact.fingerprint).toBe(spread.fingerprint);
  expect(score).toBeLessThan(.8);
  expect(score).toBeLessThan(1);
 });
 it('keeps component layout invariant to rigid transforms, scale, and retessellation',async()=>{
  const assembly=(segments:number)=>{
   const root=new THREE.Group();
   for(const x of [-1.05,1.05]){const part=new THREE.Mesh(new THREE.BoxGeometry(2,2,2,segments,segments,segments));part.position.x=x;root.add(part)}
   return root;
  };
  const original=assembly(1);
  const transformed=original.clone();transformed.rotation.set(.4,.8,1.1);transformed.position.set(100,-30,8);transformed.scale.setScalar(2.5);
  const retessellated=assembly(3);
  const a=await fingerprintGeometry(original),b=await fingerprintGeometry(transformed),c=await fingerprintGeometry(retessellated);
  expect(geometrySimilarityScore(a.descriptor,b.descriptor)).toBeCloseTo(1,7);
  expect(geometrySimilarityScore(a.descriptor,c.descriptor)).toBeGreaterThanOrEqual(.8);
 });
 it('distinguishes different box proportions',async()=>{
 const a=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4)));
 const b=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,8)));
 expect(a.fingerprint).not.toBe(b.fingerprint);
  // 80% is the UI's default minimum similarity score; this known negative stays below it.
  expect(overlap(a.descriptor,b.descriptor)).toBeLessThan(0.8);
  expect(geometrySimilarityScore(a.descriptor,b.descriptor)).toBeLessThan(0.8);
 });
 it('measures known unrelated shapes below the default candidate threshold',async()=>{
  const reference=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4)));
  const unrelated:Array<[string,THREE.BufferGeometry]>=[
   ['elongated box',new THREE.BoxGeometry(2,3,8)],
   ['cube',new THREE.BoxGeometry(2,2,2)],
   ['thin box',new THREE.BoxGeometry(2,3,.5)],
   ['sphere',new THREE.SphereGeometry(1,8,6)],
   ['high resolution sphere',new THREE.SphereGeometry(1,24,16)],
   ['cylinder',new THREE.CylinderGeometry(0.8,1.1,3,12)],
   ['wide cylinder',new THREE.CylinderGeometry(2,2,1,24)],
   ['cone',new THREE.ConeGeometry(1,2,16)],
   ['torus',new THREE.TorusGeometry(1,0.25,8,16)],
   ['torus knot',new THREE.TorusKnotGeometry(.9,.22,64,8)],
   ['octahedron',new THREE.OctahedronGeometry(1)],
   ['tetrahedron',new THREE.TetrahedronGeometry(1)],
   ['icosahedron',new THREE.IcosahedronGeometry(1,1)],
   ['dodecahedron',new THREE.DodecahedronGeometry(1,1)],
   ['plane',new THREE.PlaneGeometry(4,5,2,3)],
   ['capsule',new THREE.CapsuleGeometry(.8,2,4,12)],
   ['lathe',new THREE.LatheGeometry([new THREE.Vector2(.2,-1),new THREE.Vector2(1,0),new THREE.Vector2(.4,1)],20)],
  ];
  const falseCandidates:string[]=[];
  for(const [name,geometry] of unrelated){
   const candidate=await fingerprintGeometry(new THREE.Mesh(geometry));
   const score=geometrySimilarityScore(reference.descriptor,candidate.descriptor)!;
   if(score>=0.8)falseCandidates.push(`${name}: ${score.toFixed(3)}`);
  }
  expect(falseCandidates).toEqual([]);
 });
 it('keeps regular uniform subdivisions as similar, non-identical tessellations',async()=>{
  const coarse=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4)));
  expect(coarse.triangleCount).toBe(12);
  for(const segments of [2,4,8]){
   const subdivided=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4,segments,segments,segments)));
   expect(subdivided.triangleCount).toBe(12*segments*segments);
   expect(coarse.fingerprint).not.toBe(subdivided.fingerprint);
   expect(overlap(coarse.descriptor,subdivided.descriptor)).toBeCloseTo(1,10);
   expect(geometrySimilarityScore(coarse.descriptor,subdivided.descriptor)).toBeCloseTo(1,10);
  }
 });
 it('keeps anisotropic subdivisions above the manual review threshold',async()=>{
  const coarse=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4)));
  const retessellated=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4,2,3,5)));
  expect(retessellated.triangleCount).toBe(4*(2*3+2*5+3*5));
  expect(retessellated.fingerprint).not.toBe(coarse.fingerprint);
  const score=geometrySimilarityScore(coarse.descriptor,retessellated.descriptor)!;
  expect(score).toBeCloseTo(.8+.2*overlap(coarse.descriptor,retessellated.descriptor),10);
  expect(score).toBeGreaterThanOrEqual(.8);
 });
 it('rejects geometry made only of degenerate triangles',async()=>{
  const geometry=new THREE.BufferGeometry();
  geometry.setAttribute('position',new THREE.Float32BufferAttribute([0,0,0,1,0,0,2,0,0],3));
  await expect(fingerprintGeometry(new THREE.Mesh(geometry))).rejects.toThrow('No nondegenerate triangles');
 });
 it('does not give an unrelated sphere the box signature',async()=>{
  const box=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4)));
  const sphere=await fingerprintGeometry(new THREE.Mesh(new THREE.SphereGeometry(1,8,6)));
  expect(sphere.fingerprint).not.toBe(box.fingerprint);
 });
 it('matches equivalent triangle geometry across OFF, STL, OBJ and PLY',async()=>{
  const off=await parseModel(buffer('OFF\n3 1 0\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2'),'off');
  const stl=await parseModel(buffer('solid triangle\n facet normal 0 0 1\n  outer loop\n   vertex 0 0 0\n   vertex 1 0 0\n   vertex 0 1 0\n  endloop\n endfacet\nendsolid triangle'),'stl');
  const obj=await parseModel(buffer('v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3'),'obj');
  const ply=await parseModel(buffer('ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2'),'ply');
  const results=await Promise.all([off,stl,obj,ply].map(fingerprintGeometry));
  expect(new Set(results.map(result=>result.fingerprint)).size).toBe(1);
 });
 it('bounds the expanded size and entry count of 3MF packages',()=>{
  const model='<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><object id="1" type="model"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object></resources><build><item objectid="1"/></build></model>';
  const contentTypes='<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>';
  const relationships='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>';
  const packed=zipSync({'[Content_Types].xml':new TextEncoder().encode(contentTypes),'_rels/.rels':new TextEncoder().encode(relationships),'3D/3dmodel.model':new TextEncoder().encode(model)});
  const raw=packed.buffer.slice(packed.byteOffset,packed.byteOffset+packed.byteLength) as ArrayBuffer;
  expect(()=>validate3mfArchive(raw)).not.toThrow();
  expect(()=>validate3mfArchive(raw,8)).toThrow('3MF expanded size limit exceeded');
  expect(()=>validate3mfArchive(raw,128*1024*1024,2)).toThrow('3MF archive entry limit exceeded');
  const missingRels=zipSync({'3D/3dmodel.model':new TextEncoder().encode(model)});
  const invalid=missingRels.buffer.slice(missingRels.byteOffset,missingRels.byteOffset+missingRels.byteLength) as ArrayBuffer;
  expect(()=>validate3mfArchive(invalid)).toThrow('3MF archive is missing its model or relationship part');
 });
 it('rejects empty geometry',async()=>{await expect(fingerprintGeometry(new THREE.Group())).rejects.toThrow('No nondegenerate triangles')});
});
