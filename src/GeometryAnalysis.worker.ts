import {parseModel} from './Formats';
import {fingerprintGeometry} from './GeometryFingerprint';
import {validate3mfArchive} from './Safe3mf';
self.onmessage=async(e:MessageEvent<{raw:ArrayBuffer;format:string}>)=>{
 try{if(!['stl','obj','ply','off','3mf'].includes(e.data.format))throw Error('Unsupported background geometry format');
 if(e.data.raw.byteLength>64*1024*1024)throw Error('Geometry file limit exceeded');
 if(e.data.format==='3mf')validate3mfArchive(e.data.raw);
 const root=await parseModel(e.data.raw,e.data.format);self.postMessage({result:await fingerprintGeometry(root)});
 }catch(error){self.postMessage({error:String(error)})}
};
