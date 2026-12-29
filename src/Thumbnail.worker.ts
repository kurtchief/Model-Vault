import * as THREE from 'three';
import {DeferredFbxThumbnailError} from './FbxResources';
import {DeferredGltfThumbnailError} from './GltfResources';
import {DeferredObjThumbnailError} from './ObjMaterials';
import {parseModelForWorker} from './Formats';
self.onmessage=async(e:MessageEvent<{raw:ArrayBuffer;format:string}>)=>{
 let obj:THREE.Object3D|undefined;
 try{
  obj=await parseModelForWorker(e.data.raw,e.data.format);
  obj.updateMatrixWorld(true);
  const meshes:{kind:string;positions:Float32Array;normals?:Float32Array;colors?:Float32Array;indices?:Uint32Array;matrix:number[];color:number}[]=[];
  const transfer:Transferable[]=[];let budget=0;
  obj.traverse(o=>{
   if(!(o instanceof THREE.Mesh||o instanceof THREE.Points||o instanceof THREE.Line))return;
   const g=o.geometry,p=g.getAttribute('position');if(!p)return;
   const copy=(a:THREE.BufferAttribute|THREE.InterleavedBufferAttribute|undefined)=>{if(!a)return undefined;budget+=a.count*a.itemSize*4;if(budget>128*1024*1024)throw Error('Thumbnail geometry budget exceeded');const out=new Float32Array(a.count*a.itemSize);for(let i=0;i<a.count;i++)for(let j=0;j<a.itemSize;j++)out[i*a.itemSize+j]=j===0?a.getX(i):j===1?a.getY(i):j===2?a.getZ(i):a.getW(i);transfer.push(out.buffer);return out};
   const positions=copy(p)!;const normals=copy(g.getAttribute('normal'));const colors=copy(g.getAttribute('color'));let indices:Uint32Array|undefined;
   if(g.index){budget+=g.index.count*4;if(budget>128*1024*1024)throw Error('Thumbnail geometry budget exceeded');indices=new Uint32Array(g.index.array);transfer.push(indices.buffer as ArrayBuffer)}
   const mat=Array.isArray(o.material)?o.material[0]:o.material;
   const color=mat&&'color' in mat&&mat.color instanceof THREE.Color?mat.color.getHex():0x86a8ed;
   meshes.push({kind:o instanceof THREE.Points?'points':o instanceof THREE.LineSegments?'segments':o instanceof THREE.Line?'line':'mesh',positions,normals,colors,indices,matrix:o.matrixWorld.toArray(),color});
  });
  if(!meshes.length)throw Error('Empty thumbnail geometry');
  self.postMessage({meshes},{transfer});
 }catch(e){if(e instanceof DeferredGltfThumbnailError)self.postMessage({deferred:e.reason});else if(e instanceof DeferredFbxThumbnailError)self.postMessage({deferred:'external-textures'});else if(e instanceof DeferredObjThumbnailError)self.postMessage({deferred:'external-materials'});else self.postMessage({error:String(e)})}
};
