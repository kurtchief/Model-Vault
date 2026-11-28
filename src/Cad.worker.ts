import init from 'occt-import-js';
import wasm from 'occt-import-js/dist/occt-import-js.wasm?url';
self.onmessage=async(e:MessageEvent<{raw:ArrayBuffer;format:string}>)=>{try{
 const occt=await init({locateFile:()=>wasm});const params={linearUnit:'millimeter',linearDeflectionType:'bounding_box_ratio',linearDeflection:0.001,angularDeflection:0.5};
 const result=(['step','stp'].includes(e.data.format)?occt.ReadStepFile(new Uint8Array(e.data.raw),params):occt.ReadIgesFile(new Uint8Array(e.data.raw),params)) as {success:boolean;meshes:{attributes:{position:{array:number[]};normal?:{array:number[]}};index:{array:number[]};color?:number[]}[]};
 if(!result.success)throw Error('CAD tessellation failed');let count=0;const transfer:ArrayBuffer[]=[];
 const meshes=result.meshes.map(m=>{count+=m.index.array.length;if(count>6000000)throw Error('CAD triangle limit exceeded');const positions=new Float32Array(m.attributes.position.array),indices=new Uint32Array(m.index.array),normals=m.attributes.normal?new Float32Array(m.attributes.normal.array):undefined;transfer.push(positions.buffer,indices.buffer);if(normals)transfer.push(normals.buffer);return {positions,indices,normals,color:m.color}});
 self.postMessage({meshes},{transfer});
 }catch(err){self.postMessage({error:String(err)})}};
