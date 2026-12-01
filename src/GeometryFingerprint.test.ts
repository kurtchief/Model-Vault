import {describe,it,expect} from 'vitest';
import * as THREE from 'three';
import {fingerprintGeometry} from './GeometryFingerprint';
describe('geometry candidate fingerprint',()=>{
 it('ignores rigid transformations and uniform scale',async()=>{
 const a=new THREE.Mesh(new THREE.BoxGeometry(2,3,4));const b=a.clone();
 b.rotation.set(.3,.7,1.2);b.position.set(10,-4,7);b.scale.setScalar(3);
 const x=await fingerprintGeometry(a),y=await fingerprintGeometry(b);
 expect(x.fingerprint).toBe(y.fingerprint);expect(x.triangleCount).toBe(12);
 });
 it('distinguishes different box proportions',async()=>{
 const a=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,4)));
 const b=await fingerprintGeometry(new THREE.Mesh(new THREE.BoxGeometry(2,3,8)));
 expect(a.fingerprint).not.toBe(b.fingerprint);
 });
 it('rejects empty geometry',async()=>{await expect(fingerprintGeometry(new THREE.Group())).rejects.toThrow('No nondegenerate triangles')});
});
