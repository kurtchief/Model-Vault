import * as THREE from 'three';
// Keep this version in sync with GEOMETRY_ALGORITHM in src-tauri/src/geometry_analysis.rs.
export const geometryAlgorithm=1;
export type GeometryFingerprint={algorithm:number;triangleCount:number;fingerprint:string;descriptor:number[]};
// Invariant triangle edge distributions are candidate signatures, not proof of congruence.
export async function fingerprintGeometry(root:THREE.Object3D):Promise<GeometryFingerprint>{
 root.updateMatrixWorld(true);
 const edges:number[]=[];let count=0;let max=0;
 const a=new THREE.Vector3(),b=new THREE.Vector3(),c=new THREE.Vector3(),u=new THREE.Vector3(),v=new THREE.Vector3();
 root.traverse(obj=>{
 if(!(obj instanceof THREE.Mesh))return;
 const g=obj.geometry as THREE.BufferGeometry,p=g.getAttribute('position'),idx=g.getIndex();
 if(!p)return;const n=idx?idx.count:p.count;if(n%3!==0)throw Error('Incomplete triangle geometry');
 if(count+n/3>500000)throw Error('Geometry analysis triangle limit exceeded');
 for(let i=0;i<n;i+=3){
 a.fromBufferAttribute(p,idx?idx.getX(i):i).applyMatrix4(obj.matrixWorld);
 b.fromBufferAttribute(p,idx?idx.getX(i+1):i+1).applyMatrix4(obj.matrixWorld);
 c.fromBufferAttribute(p,idx?idx.getX(i+2):i+2).applyMatrix4(obj.matrixWorld);
 const lengths=[a.distanceTo(b),b.distanceTo(c),c.distanceTo(a)].sort((x,y)=>x-y);
 const area=u.subVectors(b,a).cross(v.subVectors(c,a)).length()/2;
 if(!lengths.every(Number.isFinite)||!Number.isFinite(area))throw Error('Non-finite geometry');
 if(area===0)continue;
 max=Math.max(max,lengths[2]);edges.push(...lengths);count++;
 }
 });
 if(!count||!max)throw Error('No nondegenerate triangles');
 const bins=Array<number>(32).fill(0);const signatures:string[]=[];
 for(let i=0;i<count;i++){
 const e=edges.slice(i*3,i*3+3).map(x=>x/max);
 signatures.push(e.map(x=>Math.round(x*100000)).join(','));
 for(const x of e)bins[Math.min(31,Math.floor(x*32))]++;
 }
 signatures.sort();
 const bytes=new TextEncoder().encode(signatures.join(';'));
 const hash=await crypto.subtle.digest('SHA-256',bytes);
 return {algorithm:geometryAlgorithm,triangleCount:count,fingerprint:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join(''),descriptor:bins.map(x=>x/(count*3))};
}
