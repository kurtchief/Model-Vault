import * as THREE from 'three';
import {STLLoader} from 'three/addons/loaders/STLLoader.js';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {PLYLoader} from 'three/addons/loaders/PLYLoader.js';
import {ThreeMFLoader} from 'three/addons/loaders/3MFLoader.js';
import {AMFLoader} from 'three/addons/loaders/AMFLoader.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {FBXLoader} from 'three/addons/loaders/FBXLoader.js';
import {invoke} from '@tauri-apps/api/core';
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
 for(let j=0;j<nv*3;j++){const n=Number(tokens[i++]);if(!Number.isFinite(n))throw Error('Invalid OFF coordinate');vertices.push(n)}
 for(let j=0;j<nf;j++){const n=integer();if(n<3||n>10000||indices.length+(n-2)*3>3000000)throw Error('Invalid OFF face');const face=Array.from({length:n},integer);if(face.some(k=>k>=nv))throw Error('Invalid OFF index');for(let k=1;k<n-1;k++)indices.push(face[0],face[k],face[k+1])}
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));g.setIndex(indices);return g
}
type CadMesh={positions:number[];indices:number[];normals?:number[];color?:number[]};
type CadResult={success:boolean;meshes:CadMesh[]};
async function cad(raw:ArrayBuffer,format:string){
 const {default:init}=await import('occt-import-js');
 const {default:wasm}=await import('occt-import-js/dist/occt-import-js.wasm?url');
 const occt=await init({locateFile:()=>wasm});
 const params={linearUnit:'millimeter',linearDeflectionType:'bounding_box_ratio',linearDeflection:0.001,angularDeflection:0.5};
 const result=(['step','stp'].includes(format)?occt.ReadStepFile(new Uint8Array(raw),params):occt.ReadIgesFile(new Uint8Array(raw),params)) as {success:boolean;meshes:{attributes:{position:{array:number[]};normal?:{array:number[]}};index:{array:number[]};color?:number[]}[]};
 if(!result.success)throw Error('CAD tessellation failed');
 const group=new THREE.Group();let count=0;
 for(const m of result.meshes){const p=m.attributes.position.array;const idx=m.index.array;count+=idx.length;if(count>6000000)throw Error('CAD triangle limit exceeded');const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setIndex(Array.from(idx));if(m.attributes.normal)g.setAttribute('normal',new THREE.Float32BufferAttribute(m.attributes.normal.array,3));const o=mesh(g);if(m.color)o.material.color.setRGB(m.color[0],m.color[1],m.color[2]);group.add(o)}return group
}
export async function loadModel(id:number,format:string):Promise<THREE.Object3D>{
 const raw=await invoke<ArrayBuffer>('model_bytes',{id});const text=()=>new TextDecoder().decode(raw);
 switch(format){
 case 'stl':return mesh(new STLLoader().parse(raw));
 case 'obj':return new OBJLoader(manager()).parse(text());
 case 'ply':{const g=new PLYLoader().parse(raw);if(!g.index){return new THREE.Points(g,new THREE.PointsMaterial({size:0.02,vertexColors:!!g.getAttribute('color'),color:0x86a8ed}))}return mesh(g)}
 case 'off':return mesh(parseOff(text()));
 case '3mf':return new ThreeMFLoader(manager()).parse(raw);
 case 'amf':return new AMFLoader(manager()).parse(raw);
 case 'glb':case 'gltf':return (await new GLTFLoader(manager()).parseAsync(format==='gltf'?text():raw,'')).scene;
 case 'fbx':return new FBXLoader(manager()).parse(raw,'');
 case 'step':case 'stp':case 'iges':case 'igs':return cad(raw,format);
 default:throw Error('Unsupported preview format');
 }
}
