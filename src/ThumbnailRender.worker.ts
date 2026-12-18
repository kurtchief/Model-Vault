import * as THREE from 'three';
import {parseModelForWorker} from './Formats';
import {DeferredFbxThumbnailError} from './FbxResources';
import {DeferredGltfThumbnailError} from './GltfResources';
import {DeferredObjThumbnailError} from './ObjMaterials';
import {sceneFor} from './ThumbnailScene';
self.onmessage=async(e:MessageEvent<{raw:ArrayBuffer;format:string}>)=>{
 let renderer:THREE.WebGLRenderer|undefined;
 try{
  if(typeof OffscreenCanvas==='undefined'){self.postMessage({unsupported:true});return}
  const canvas=new OffscreenCanvas(192,144);
  try{renderer=new THREE.WebGLRenderer({canvas:canvas as unknown as HTMLCanvasElement,antialias:true,preserveDrawingBuffer:true})}catch{self.postMessage({unsupported:true});return}
  const obj=await parseModelForWorker(e.data.raw,e.data.format);
  let bytes=0;obj.traverse(o=>{if(o instanceof THREE.Mesh||o instanceof THREE.Points||o instanceof THREE.Line){for(const a of Object.values((o.geometry as THREE.BufferGeometry).attributes))bytes+=a.count*a.itemSize*4;bytes+=(o.geometry.index?.count??0)*4}});
  if(bytes>128*1024*1024)throw Error('Thumbnail geometry budget exceeded');
  const {scene,camera}=sceneFor(obj,192,144,e.data.format);
  renderer.setSize(192,144,false);renderer.render(scene,camera);
  const blob=await canvas.convertToBlob({type:'image/webp',quality:0.88});
  const bytesOut=new Uint8Array(await blob.arrayBuffer());let binary='';for(let i=0;i<bytesOut.length;i+=8192)binary+=String.fromCharCode(...bytesOut.subarray(i,i+8192));const data='data:'+blob.type+';base64,'+btoa(binary);
  self.postMessage({data});
 }catch(e){if(e instanceof DeferredGltfThumbnailError)self.postMessage({deferred:e.reason});else if(e instanceof DeferredFbxThumbnailError)self.postMessage({deferred:'external-textures'});else if(e instanceof DeferredObjThumbnailError)self.postMessage({deferred:'external-materials'});else self.postMessage({error:String(e)})}
 finally{renderer?.dispose()}
};
