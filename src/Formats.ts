import * as THREE from 'three';
import {STLLoader} from 'three/addons/loaders/STLLoader.js';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {PLYLoader} from 'three/addons/loaders/PLYLoader.js';
import {ThreeMFLoader} from 'three/addons/loaders/3MFLoader.js';
import {AMFLoader} from 'three/addons/loaders/AMFLoader.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {FBXLoader} from 'three/addons/loaders/FBXLoader.js';
import {invoke} from '@tauri-apps/api/core';
import {DRACOLoader} from 'three/addons/loaders/DRACOLoader.js';
import type {KTX2Loader} from 'three/addons/loaders/KTX2Loader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import dracoJs from 'three/examples/jsm/libs/draco/gltf/draco_wasm_wrapper.js?url';
import dracoWasm from 'three/examples/jsm/libs/draco/gltf/draco_decoder.wasm?url';
import basisJs from 'three/examples/jsm/libs/basis/basis_transcoder.js?url';
import basisWasm from 'three/examples/jsm/libs/basis/basis_transcoder.wasm?url';
import {DeferredObjThumbnailError,objMaterialLibraries,parseObjWithMaterials} from './ObjMaterials';
import {DeferredGltfThumbnailError,gltfBackgroundUnsupportedReason,gltfDocument,gltfResourceUris} from './GltfResources';
import {DeferredFbxThumbnailError,fbxTextures} from './FbxResources';
import {readArchiveCompanions,type ArchiveModelReference} from './ArchiveCompanions';
import {prepareAmfData} from './SafeAmf';
import {MAX_3MF_METADATA_XML_BYTES,validate3mfXmlParts} from './Safe3mf';
import {parseAmfGeometry} from './AmfGeometry';
import {parseThreeMfGeometry} from './ThreeMfGeometry';
import {modelContentSha256,type ModelCompanionBytes} from './ModelContentFingerprint';
export const formats=['stl','obj','ply','3mf','amf','glb','gltf','fbx','off','step','stp','iges','igs'];
export function localResource(url:string){if(/^(data:|blob:)/i.test(url))return url;throw Error('External model resources are disabled: '+url.slice(0,120))}
function manager(){return new THREE.LoadingManager().setURLModifier(localResource)}
function mesh(g:THREE.BufferGeometry){if(!g.getAttribute('normal'))g.computeVertexNormals();return new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:0x86a8ed,vertexColors:!!g.getAttribute('color'),side:THREE.DoubleSide}))}
export function parseOff(text:string){
 const tokens=text.replace(/#[^\n]*/g,'').trim().split(/\s+/);let i=0;
 if(tokens[i++]!=='OFF')throw Error('Only standard ASCII OFF is supported');
 const integer=()=>{const n=Number(tokens[i++]);if(!Number.isSafeInteger(n)||n<0)throw Error('Invalid OFF integer');return n};
 const nv=integer(),nf=integer();integer();if(nv>1000000||nf>1000000)throw Error('OFF geometry limit exceeded');
 const vertices:number[]=[];const indices:number[]=[];
 for(let j=0;j<nv*3;j++){const n=Number(tokens[i++]);if(!Number.isFinite(n)||!Number.isFinite(Math.fround(n)))throw Error('Invalid OFF coordinate');vertices.push(n)}
 for(let j=0;j<nf;j++){const n=integer();if(n<3||n>10000||indices.length+(n-2)*3>3000000)throw Error('Invalid OFF face');const face=Array.from({length:n},integer);if(face.some(k=>k>=nv))throw Error('Invalid OFF index');const points=face.map(k=>new THREE.Vector3(...vertices.slice(k*3,k*3+3) as [number,number,number]));const normal=new THREE.Vector3();for(let k=0;k<n;k++){const a=points[k],b=points[(k+1)%n];normal.x+=(a.y-b.y)*(a.z+b.z);normal.y+=(a.z-b.z)*(a.x+b.x);normal.z+=(a.x-b.x)*(a.y+b.y)}if(normal.lengthSq()===0)throw Error('Degenerate OFF face');const axis=[Math.abs(normal.x),Math.abs(normal.y),Math.abs(normal.z)].indexOf(Math.max(Math.abs(normal.x),Math.abs(normal.y),Math.abs(normal.z)));const projected=points.map(v=>axis===0?new THREE.Vector2(v.y,v.z):axis===1?new THREE.Vector2(v.x,v.z):new THREE.Vector2(v.x,v.y));const tris=THREE.ShapeUtils.triangulateShape(projected,[]);if(tris.length!==n-2)throw Error('Invalid OFF polygon');for(const t of tris)indices.push(face[t[0]],face[t[1]],face[t[2]])}
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));g.setIndex(indices);return g
}
type CadMesh={positions:Float32Array;indices:Uint32Array;normals?:Float32Array;color?:number[]};
async function cad(raw:ArrayBuffer,format:string){
 const worker=new Worker(new URL('./Cad.worker.ts',import.meta.url),{type:'module'});
 const meshes=await new Promise<CadMesh[]>((resolve,reject)=>{const timer=setTimeout(()=>{worker.terminate();reject(Error('CAD preview timed out'))},120000);const finish=()=>{clearTimeout(timer);worker.terminate()};worker.onmessage=e=>{finish();if(e.data.error)reject(Error(e.data.error));else resolve(e.data.meshes)};worker.onerror=e=>{finish();reject(Error(e.message))};worker.postMessage({raw,format},[raw])});
 const group=new THREE.Group();for(const m of meshes){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(m.positions,3));g.setIndex(new THREE.BufferAttribute(m.indices,1));if(m.normals)g.setAttribute('normal',new THREE.BufferAttribute(m.normals,3));const o=mesh(g);if(m.color)o.material.color.setRGB(m.color[0],m.color[1],m.color[2]);group.add(o)}return group
}
export async function loadModel(id:number,format:string,locationId:number):Promise<THREE.Object3D>{
 if(!Number.isSafeInteger(locationId)||locationId<=0)throw Error('A selected model location is required');
 const raw=await invoke<ArrayBuffer>('model_bytes',{id,locationId});return parseModel(raw,format,id,undefined,locationId);
}
export async function loadModelWithContentSha256(id:number,format:string,locationId:number):Promise<{object:THREE.Object3D;contentSha256:string}>{
 if(!Number.isSafeInteger(locationId)||locationId<=0)throw Error('A selected model location is required');
 const raw=await invoke<ArrayBuffer>('model_bytes',{id,locationId});const companions:ModelCompanionBytes[]=[];
 const object=await parseModel(raw,format,id,undefined,locationId,(path,bytes)=>companions.push({path,bytes}));
 return {object,contentSha256:await modelContentSha256(raw,companions)};
}
export async function parseModelForWorker(raw:ArrayBuffer,format:string):Promise<THREE.Object3D>{
 const normalized=format.toLowerCase();
 if(normalized==='gltf'||normalized==='glb'){
  const deferred=gltfBackgroundUnsupportedReason(raw,normalized);
  if(deferred)throw new DeferredGltfThumbnailError(deferred);
 }
 if(normalized==='obj'&&objMaterialLibraries(new TextDecoder().decode(raw)).length)throw new DeferredObjThumbnailError();
 if(normalized==='fbx'&&fbxTextures(raw,true).length)throw new DeferredFbxThumbnailError();
 if(normalized==='amf')return Promise.resolve(parseAmfGeometry(raw));
 if(normalized==='3mf')return Promise.resolve(parseThreeMfGeometry(raw));
 return parseModel(raw,normalized);
}
export async function parseModel(raw:ArrayBuffer,format:string,id=0,archive?:ArchiveModelReference,locationId?:number,onCompanionRead?:(path:string,bytes:ArrayBuffer)=>void):Promise<THREE.Object3D>{const text=()=>new TextDecoder().decode(raw);
 const companion=async(relative:string)=>{if(!Number.isSafeInteger(locationId)||!locationId)throw Error('A selected model location is required for filesystem companions');const bytes=await invoke<ArrayBuffer>('model_companion',{id,locationId,relative});onCompanionRead?.(relative,bytes);return bytes};
 switch(format){
 case 'stl':return mesh(new STLLoader().parse(raw));
 case 'obj':return archive
  ? parseObjWithMaterials(text(),async()=>{throw Error('Missing archive companion batch')},paths=>readArchiveCompanions(archive,paths))
  : id
  ? parseObjWithMaterials(text(),companion)
  : new OBJLoader(manager()).parse(text());
 case 'ply':{const g=new PLYLoader().parse(raw);if(!g.index){return new THREE.Points(g,new THREE.PointsMaterial({size:0.02,vertexColors:!!g.getAttribute('color'),color:0x86a8ed}))}return mesh(g)}
 case 'off':return mesh(parseOff(text()));
 case '3mf':validate3mfXmlParts(raw);return new ThreeMFLoader(manager()).parse(raw);
 case 'amf':return new AMFLoader(manager()).parse(prepareAmfData(raw));
 case 'glb':case 'gltf':return loadGltf(raw,format,archive,archive?undefined:companion);
 case 'fbx':return archive?loadFbxArchive(archive,raw):id?loadFbx(raw,companion):new FBXLoader(manager()).parse(raw,'');
 case 'step':case 'stp':case 'iges':case 'igs':return cad(raw,format);
 default:throw Error('Unsupported preview format');
 }
}

async function loadFbx(raw:ArrayBuffer,readCompanion:(relative:string)=>Promise<ArrayBuffer>){
 const urls=new Map<string,string>();let total=0;
 const mgr=new THREE.LoadingManager().setURLModifier(url=>urls.get(url)??localResource(url));
 let started=false,failed=false,finish:()=>void=()=>{};
 const loaded=new Promise<void>(resolve=>{finish=resolve});
 mgr.onStart=()=>{started=true};mgr.onError=()=>{failed=true};mgr.onLoad=()=>finish();
 try{
  for(const texture of fbxTextures(raw)){
   const bytes=await readCompanion(texture.relative);
   total+=bytes.byteLength;if(total>128*1024*1024)throw Error('FBX texture budget exceeded');
   urls.set(texture.loaderName,URL.createObjectURL(new Blob([bytes])));
  }
  const object=new FBXLoader(mgr).parse(raw,'');
  if(started){let timer:ReturnType<typeof setTimeout>|undefined;try{
   await Promise.race([loaded,new Promise<never>((_,reject)=>{timer=setTimeout(()=>reject(Error('FBX texture loading timed out')),30000)})]);
  }finally{if(timer)clearTimeout(timer)}}
  if(failed)throw Error('FBX texture loading failed');
  return object;
 }finally{for(const url of urls.values())URL.revokeObjectURL(url)}
}

async function loadGltf(raw:ArrayBuffer,format:string,archive?:ArchiveModelReference,readCompanion?:(relative:string)=>Promise<ArrayBuffer>){
 const urls=new Map<string,string>();
 const mgr=new THREE.LoadingManager().setURLModifier(url=>{if(url.endsWith('/draco_wasm_wrapper.js'))return dracoJs;if(url.endsWith('/draco_decoder.wasm'))return dracoWasm;if(url.endsWith('/basis_transcoder.js'))return basisJs;if(url.endsWith('/basis_transcoder.wasm'))return basisWasm;return urls.get(url)??localResource(url)});
 const draco=new DRACOLoader(mgr).setDecoderPath('/modelvault-draco/').setDecoderConfig({type:'wasm'});const loader=new GLTFLoader(mgr).setDRACOLoader(draco).setMeshoptDecoder(MeshoptDecoder);
 let basis:KTX2Loader|undefined;let probe:THREE.WebGLRenderer|undefined;
 try{
 const document=gltfDocument(raw,format as 'gltf'|'glb');
 if(document.extensionsUsed?.includes('KHR_texture_basisu')||document.extensionsRequired?.includes('KHR_texture_basisu')){
  const {KTX2Loader}=await import('three/addons/loaders/KTX2Loader.js');
  probe=new THREE.WebGLRenderer({antialias:false});
  basis=new KTX2Loader(mgr).setTranscoderPath('/modelvault-basis/').setWorkerLimit(2).detectSupport(probe);
  loader.setKTX2Loader(basis);
 }
 const uris=gltfResourceUris(raw,format as 'gltf'|'glb',document);let total=0;
 if(archive){const resources=await readArchiveCompanions(archive,uris.map(uri=>decodeURIComponent(uri)));for(const uri of uris){const bytes=resources.get(decodeURIComponent(uri));if(!bytes)throw Error('Missing glTF companion');total+=bytes.byteLength;if(total>128*1024*1024)throw Error('Companion resource budget exceeded');urls.set(uri,URL.createObjectURL(new Blob([bytes])))}}
 else for(const uri of uris){if(!readCompanion)throw Error('External glTF resources require a selected catalog location');const bytes=await readCompanion(decodeURIComponent(uri));total+=bytes.byteLength;if(total>128*1024*1024)throw Error('Companion resource budget exceeded');urls.set(uri,URL.createObjectURL(new Blob([bytes])))}
 return (await loader.parseAsync(raw,'')).scene;
 }finally{draco.dispose();if(basis?.transcoderPending)basis.dispose();probe?.dispose();probe?.forceContextLoss();for(const url of urls.values())URL.revokeObjectURL(url)}
}
async function loadFbxArchive(archive:ArchiveModelReference,raw:ArrayBuffer){
 const textures=fbxTextures(raw);const resources=await readArchiveCompanions(archive,textures.map(texture=>texture.relative));
 const urls=new Map<string,string>();let total=0;
 try{for(const texture of textures){const bytes=resources.get(texture.relative);if(!bytes)throw Error('Missing FBX texture');total+=bytes.byteLength;if(total>128*1024*1024)throw Error('FBX texture budget exceeded');urls.set(texture.loaderName,URL.createObjectURL(new Blob([bytes])))}
 const mgr=new THREE.LoadingManager().setURLModifier(url=>urls.get(url)??localResource(url));let started=false,failed=false,finish:()=>void=()=>{};const loaded=new Promise<void>(resolve=>{finish=resolve});mgr.onStart=()=>{started=true};mgr.onError=()=>{failed=true};mgr.onLoad=()=>finish();const object=new FBXLoader(mgr).parse(raw,'');if(started){let timer:ReturnType<typeof setTimeout>|undefined;try{await Promise.race([loaded,new Promise<never>((_,reject)=>{timer=setTimeout(()=>reject(Error('FBX texture loading timed out')),30000)})])}finally{if(timer)clearTimeout(timer)}}if(failed)throw Error('FBX texture loading failed');return object;
 }finally{for(const url of urls.values())URL.revokeObjectURL(url)}
}
export async function packageMetadata(id:number,locationId:number):Promise<string>{
 const raw=await invoke<ArrayBuffer>('model_bytes',{id,locationId});
 const model=validate3mfXmlParts(raw,MAX_3MF_METADATA_XML_BYTES);
 if(!model)return '3MF model metadata unavailable';
 const xml=new DOMParser().parseFromString(new TextDecoder().decode(model),'application/xml');
 if(xml.getElementsByTagName('parsererror').length)throw Error('Invalid 3MF XML');
 const root=xml.documentElement;
 const fields=Array.from(xml.getElementsByTagNameNS('*','metadata')).slice(0,30).map(n=>(n.getAttribute('name')??'Metadata')+': '+(n.textContent??'').slice(0,500));
 return ['Unit: '+(root.getAttribute('unit')??'millimeter'),'Build items: '+xml.getElementsByTagNameNS('*','item').length,...fields].join(' · ')
}
