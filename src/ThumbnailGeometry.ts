import * as THREE from 'three';
import {invoke} from '@tauri-apps/api/core';
import type {PreviewModel} from './Preview';
import {DeferredFbxThumbnailError} from './FbxResources';
import {DeferredGltfThumbnailError} from './GltfResources';
import {DeferredObjThumbnailError} from './ObjMaterials';
type Mesh={kind:string;positions:Float32Array;normals?:Float32Array;colors?:Float32Array;indices?:Uint32Array;matrix:number[];color:number};
export const workerFormats=['stl','obj','ply','off','3mf','amf','glb','gltf','fbx'];
export function backgroundThumbnailSupported(format:string){
 return workerFormats.includes(format.toLowerCase());
}
async function sourceBytes(m:PreviewModel){
 if(m.archiveIndex!==undefined)return invoke<ArrayBuffer>('archive_stl_bytes',{id:m.id,index:m.archiveIndex,sourceSha256:m.archiveSourceHash??null});
 if(!m.location_id)throw Error('A selected model location is required');
 return invoke<ArrayBuffer>('model_bytes',{id:m.id,locationId:m.location_id});
}
export async function workerGeometry(m:PreviewModel):Promise<THREE.Object3D>{
 const raw=await sourceBytes(m);
 const worker=new Worker(new URL('./Thumbnail.worker.ts',import.meta.url),{type:'module'});
 const meshes=await new Promise<Mesh[]>((resolve,reject)=>{
  const finish=()=>{clearTimeout(timer);worker.terminate()};
  const timer=setTimeout(()=>{finish();reject(Error('Thumbnail parsing timed out'))},60000);
  worker.onmessage=e=>{finish();if(e.data.deferred==='external-textures')reject(new DeferredFbxThumbnailError());else if(e.data.deferred==='external-materials')reject(new DeferredObjThumbnailError());else if(e.data.deferred)reject(new DeferredGltfThumbnailError(e.data.deferred));else if(e.data.error)reject(Error(e.data.error));else resolve(e.data.meshes)};
  worker.onerror=e=>{finish();reject(Error(e.message||'Thumbnail worker failed'))};
  worker.onmessageerror=()=>{finish();reject(Error('Thumbnail worker message failed'))};
  try{worker.postMessage({raw,format:m.format},[raw])}catch(e){finish();reject(e)}
 });
 const group=new THREE.Group();
 for(const m of meshes){
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(m.positions,3));
  if(m.normals)g.setAttribute('normal',new THREE.BufferAttribute(m.normals,3));
  if(m.colors)g.setAttribute('color',new THREE.BufferAttribute(m.colors,3));
  if(m.indices)g.setIndex(new THREE.BufferAttribute(m.indices,1));
  const opts={color:m.color,vertexColors:!!m.colors};
  const o=m.kind==='points'?new THREE.Points(g,new THREE.PointsMaterial({...opts,size:.02})):m.kind==='segments'?new THREE.LineSegments(g,new THREE.LineBasicMaterial(opts)):m.kind==='line'?new THREE.Line(g,new THREE.LineBasicMaterial(opts)):new THREE.Mesh(g,new THREE.MeshStandardMaterial({...opts,side:THREE.DoubleSide}));
  o.matrix.fromArray(m.matrix);o.matrixAutoUpdate=false;group.add(o);
 }
 return group;
}

let offscreenUnavailable=false;
export async function workerRender(m:PreviewModel):Promise<string|undefined>{
 if(offscreenUnavailable||typeof OffscreenCanvas==='undefined')return undefined;
 const raw=await sourceBytes(m);
 const worker=new Worker(new URL('./ThumbnailRender.worker.ts',import.meta.url),{type:'module'});
 return new Promise((resolve,reject)=>{
  const finish=()=>{clearTimeout(timer);worker.terminate()};
  const timer=setTimeout(()=>{finish();reject(Error('Thumbnail rendering timed out'))},60000);
  worker.onmessage=e=>{finish();if(e.data.unsupported){offscreenUnavailable=true;resolve(undefined)}else if(e.data.deferred==='external-textures')reject(new DeferredFbxThumbnailError());else if(e.data.deferred==='external-materials')reject(new DeferredObjThumbnailError());else if(e.data.deferred)reject(new DeferredGltfThumbnailError(e.data.deferred));else if(e.data.error)reject(Error(e.data.error));else resolve(e.data.data)};
  worker.onerror=()=>{finish();offscreenUnavailable=true;resolve(undefined)};
  worker.onmessageerror=()=>{finish();offscreenUnavailable=true;resolve(undefined)};
  try{worker.postMessage({raw,format:m.format},[raw])}catch(e){finish();reject(e)}
 });
}
