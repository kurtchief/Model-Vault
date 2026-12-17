import {parseModelForWorker} from './Formats';
import {fingerprintGeometry} from './GeometryFingerprint';
import {geometrySourceHash} from './GeometrySourceHash';
self.onmessage=async(e:MessageEvent<{raw:ArrayBuffer;format:string}>)=>{
 let sourceSha256:string|undefined;
 try{if(!['stl','obj','ply','off','3mf','amf'].includes(e.data.format))throw Error('Unsupported background geometry format');
 if(e.data.raw.byteLength>64*1024*1024)throw Error('Geometry file limit exceeded');
 const contentHash=await geometrySourceHash(e.data.raw);sourceSha256=contentHash;
 const root=await parseModelForWorker(e.data.raw,e.data.format);self.postMessage({result:{...await fingerprintGeometry(root),sourceSha256:contentHash}});
 }catch(error){self.postMessage({error:String(error),sourceSha256})}
};
