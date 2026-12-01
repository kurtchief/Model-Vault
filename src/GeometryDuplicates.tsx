import {ReviewGroup} from './DuplicateReview';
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
 return <section className="panel"><h2>Geometry candidates</h2><p>Compare STL, OBJ, PLY and OFF across formats, orientation and uniform scale. Matching triangle signatures are candidates only, not proof of identical shapes. Unchanged results are reused.</p><button disabled={busy} onClick={()=>void run()}>{busy?'Analyzing…':'Analyze geometry'}</button> <button disabled={!busy} onClick={()=>{cancelled.current=true}}>Cancel after current file</button> <button onClick={()=>void refresh().catch(e=>setStatus(String(e)))}>Refresh</button><p role="status">{status}</p><ShapeSimilarity revision={rows}/><p>{hashes.length} candidate groups (up to 2,000 matching locations displayed)</p>{hashes.map(h=><div key={h}><h3>Matching triangle signatures</h3><ReviewGroup choices={rows.filter(r=>r.fingerprint===h)} label="Matching triangle signature — candidate only"/>{rows.filter(r=>r.fingerprint===h).map(m=><p key={m.location_id}>{m.format.toUpperCase()} · {m.path}</p>)}</div>)}</section>
}

type Similar={model:Model;score:number;same_signature:boolean};
type SimilarPage={matches:Similar[];examined:number;next_after:number|null};
function ShapeSimilarity({revision}:{revision:Match[]}){
 const [query,setQuery]=useState(''),[references,setReferences]=useState<Model[]>([]),[selected,setSelected]=useState<Model|null>(null),[minimum,setMinimum]=useState(80),[hits,setHits]=useState<Similar[]>([]),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[refAfter,setRefAfter]=useState(0),[moreRefs,setMoreRefs]=useState(false);
 const lookup=async(after=0)=>{setBusy(true);try{const r=await invoke<Model[]>('geometry_references',{query,after});setReferences(r.slice(0,100));setRefAfter(r.length>100?r[99].location_id:0);setMoreRefs(r.length>100);setMessage(r.length?'Choose a reference model.':'No indexed models match. Analyze geometry first.')}catch(e){setMessage(String(e))}finally{setBusy(false)}};
 const generation=useRef(0);useEffect(()=>()=>{generation.current++},[]);
 useEffect(()=>{setHits([]);setSelected(null);setReferences([]);setMoreRefs(false)},[revision]);
 const compare=async()=>{if(!selected)return;const token=++generation.current;setBusy(true);setHits([]);let after=0,examined=0,best:Similar[]=[];try{
 do{const page=await invoke<SimilarPage>('geometry_similar',{locationId:selected.location_id,after,minimum:minimum/100});if(token!==generation.current)break;examined+=page.examined;best=[...best,...page.matches].sort((a,b)=>b.score-a.score||a.model.location_id-b.model.location_id).slice(0,100);setHits(best);setMessage(examined+' indexed models compared');if(page.next_after===null)break;after=page.next_after;await new Promise(r=>setTimeout(r,20))}while(token===generation.current);
 }catch(e){if(token===generation.current)setMessage(String(e))}finally{if(token===generation.current)setBusy(false)}};
 return <details><summary>Find similar shapes</summary><p>Search the analyzed library for a reference model, then compare normalized triangle-edge distributions. Scores are heuristic histogram overlap, not confidence or proof of matching geometry. Tessellation and repeated patterns affect results.</p><div className="view-angles"><input aria-label="Reference model search" placeholder="Find analyzed model" disabled={busy} value={query} onChange={e=>setQuery(e.target.value)}/><button disabled={busy} onClick={()=>void lookup()}>Find reference</button><button disabled={busy||!moreRefs} onClick={()=>void lookup(refAfter)}>Next references</button><select aria-label="Reference model" disabled={busy} value={references.some(m=>m.location_id===selected?.location_id)?selected!.location_id:''} onChange={e=>{setSelected(references.find(m=>m.location_id===Number(e.target.value))??null);setHits([])}}><option value="">Select reference</option>{references.map(m=><option key={m.location_id} value={m.location_id}>{m.name} — {m.path}</option>)}</select></div>{selected&&<p>Reference: {selected.path}</p>}<label>Minimum overlap: {minimum}% <input type="range" min="50" max="100" value={minimum} disabled={busy} onChange={e=>{setMinimum(Number(e.target.value));setHits([])}}/></label><button disabled={busy||!selected} onClick={()=>void compare()}>Find similar models</button><button disabled={!busy} onClick={()=>{generation.current++;setBusy(false);setMessage('Search cancelled. Partial results retained.')}}>Cancel search</button><p role="status">{message}</p>{hits.length>0&&<p>Top {hits.length} candidates, sorted by overlap</p>}{hits.map(h=><div key={h.model.location_id} className="source"><div><strong>{h.model.name} — {(h.score*100).toFixed(1)}% overlap</strong><small>{h.model.path}</small><small>{h.same_signature?'Same triangle signature':'Related distribution only'}</small>{selected&&<ReviewGroup choices={[selected,h.model]} label={(h.score*100).toFixed(1)+'% histogram overlap — candidate only'}/>}</div></div>)}</details>
}
