import type {GeometryFingerprint} from './GeometryFingerprint';

type WorkerReply={result:GeometryFingerprint;error?:string};

export function startGeometryWorker(worker:Worker,raw:ArrayBuffer,format:string,timeoutMs=60000){
 let settled=false;let timer:ReturnType<typeof setTimeout>|undefined;
 let rejectResult:(reason:Error)=>void=()=>{};
 const finish=()=>{
  if(timer!==undefined)clearTimeout(timer);
  worker.onmessage=null;worker.onerror=null;worker.onmessageerror=null;
  worker.terminate();
 };
 const result=new Promise<GeometryFingerprint>((resolve,reject)=>{
  rejectResult=reject;
  const fail=(reason:Error)=>{
   if(settled)return;
   settled=true;finish();reject(reason);
  };
  timer=setTimeout(()=>fail(Error('Geometry analysis timed out')),timeoutMs);
  worker.onmessage=event=>{
   if(settled)return;
   const reply=event.data as WorkerReply;
   if(reply.error){fail(Error(reply.error));return}
   settled=true;finish();resolve(reply.result);
  };
  worker.onerror=event=>fail(Error(event.message||'Geometry worker failed'));
  worker.onmessageerror=()=>fail(Error('Geometry worker returned an unreadable result'));
  try{worker.postMessage({raw,format},[raw])}catch(error){fail(error instanceof Error?error:Error(String(error)))}
 });
 return {
  result,
  cancel:(reason=Error('Geometry analysis cancelled'))=>{
   if(settled)return;
   settled=true;finish();rejectResult(reason);
  },
 };
}
