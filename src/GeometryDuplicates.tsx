import {useState,useEffect,useRef} from 'react';
import {invoke} from '@tauri-apps/api/core';
import type {GeometryFingerprint} from './GeometryFingerprint';
type Model={location_id:number;id:number;name:string;path:string;format:string;size_bytes:number;modified_at:string};
type Match=Model&{fingerprint:string};
export function triangleKey(vertices:number[][]):string{
 return vertices.map(v=>v.map(n=>{if(!Number.isFinite(n))throw Error('Invalid geometry');return Math.round(n*100000).toString()}).join(',')).sort().join('|')
}

export function GeometryDuplicates(){
 const [busy,setBusy]=useState(false),[rows,setRows]=useState<Match[]>([]),[status,setStatus]=useState('');
 const cancelled=useRef(false);const mounted=useRef(true);
 const refresh=async()=>{const v=await invoke<Match[]>('geometry_matches');if(mounted.current)setRows(v)};
 useEffect(()=>{mounted.current=true;void refresh().catch(e=>setStatus(String(e)));return()=>{mounted.current=false;cancelled.current=true}},[]);
 const run=async()=>{setBusy(true);cancelled.current=false;let processed=0,errors=0,cursor=0;try{
 while(!cancelled.current){const batch=await invoke<Model[]>('geometry_candidates',{after:cursor});if(!batch.length)break;
 for(const m of batch){if(cancelled.current)break;cursor=m.location_id;try{
 const raw=await invoke<ArrayBuffer>('geometry_bytes',{locationId:m.location_id,sizeBytes:m.size_bytes,modifiedAt:m.modified_at});
 if(cancelled.current)break;
 const worker=new Worker(new URL('./GeometryAnalysis.worker.ts',import.meta.url),{type:'module'});
 const result=await new Promise<GeometryFingerprint>((resolve,reject)=>{const timer=setTimeout(()=>{worker.terminate();reject(Error('Geometry analysis timed out'))},60000);const finish=()=>{clearTimeout(timer);worker.terminate()};worker.onmessage=e=>{finish();if(e.data.error)reject(Error(e.data.error));else resolve(e.data.result)};worker.onerror=e=>{finish();reject(Error(e.message))};worker.postMessage({raw,format:m.format},[raw])});
 if(cancelled.current)break;
 await invoke('save_geometry',{locationId:m.location_id,sizeBytes:m.size_bytes,modifiedAt:m.modified_at,format:m.format,...result});processed++;
 }catch(e){errors++;if(mounted.current)setStatus(String(e))}
 if(mounted.current)setStatus(processed+' indexed, '+errors+' skipped');await new Promise(r=>setTimeout(r,100));
 }}
 await refresh();if(mounted.current)setStatus(processed+' indexed, '+errors+' skipped'+(cancelled.current?' (cancelled)':' (complete)'));
 }catch(e){if(mounted.current)setStatus(String(e))}finally{if(mounted.current)setBusy(false)}};
 const hashes=[...new Set(rows.map(r=>r.fingerprint))];
 return <section className="panel"><h2>Geometry candidates</h2><p>Compare STL, OBJ, PLY and OFF across formats, orientation and uniform scale. Matching triangle signatures are candidates only, not proof of identical shapes. Unchanged results are reused.</p><button disabled={busy} onClick={()=>void run()}>{busy?'Analyzing…':'Analyze geometry'}</button> <button disabled={!busy} onClick={()=>{cancelled.current=true}}>Cancel after current file</button> <button onClick={()=>void refresh().catch(e=>setStatus(String(e)))}>Refresh</button><p role="status">{status}</p><p>{hashes.length} candidate groups (up to 2,000 matching locations displayed)</p>{hashes.map(h=><div key={h}><h3>Matching triangle signatures</h3>{rows.filter(r=>r.fingerprint===h).map(m=><p key={m.location_id}>{m.format.toUpperCase()} · {m.path}</p>)}</div>)}</section>
}
