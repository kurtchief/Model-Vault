import {parseModel} from './Formats';
import {fingerprintGeometry} from './GeometryFingerprint';
import {geometrySourceHash} from './GeometrySourceHash';
import {validate3mfArchive} from './Safe3mf';
self.onmessage=async(e:MessageEvent<{raw:ArrayBuffer;format:string}>)=>{
 let sourceSha256:string|undefined;
 try{if(!['stl','obj','ply','off','3mf'].includes(e.data.format))throw Error('Unsupported background geometry format');
 if(e.data.raw.byteLength>64*1024*1024)throw Error('Geometry file limit exceeded');
 const contentHash=await geometrySourceHash(e.data.raw);sourceSha256=contentHash;
 if(e.data.format==='3mf')validate3mfArchive(e.data.raw);
 const root=await parseModel(e.data.raw,e.data.format);self.postMessage({result:{...await fingerprintGeometry(root),sourceSha256:contentHash}});
 }catch(error){self.postMessage({error:String(error),sourceSha256})}
};
