import {claimGeometry,releaseGeometry} from './AnalysisActivity';
import {ReviewGroup} from './DuplicateReview';
import {GeometryAnalysisError,hasVerifiedGeometryHash,startGeometryWorker} from './GeometryAnalysisClient';
import type {GeometryAnalysisResult} from './GeometryAnalysisClient';
import {useState,useEffect,useRef} from 'react';
import {invoke} from '@tauri-apps/api/core';
type Model={location_id:number;id:number;name:string;path:string;format:string;size_bytes:number;modified_at:string};
type Match=Model&{fingerprint:string};
export function triangleKey(vertices:number[][]):string{
 return vertices.map(v=>v.map(n=>{if(!Number.isFinite(n))throw Error('Invalid geometry');return Math.round(n*100000).toString()}).join(',')).sort().join('|')
}

export function GeometryDuplicates(){
 const [busy,setBusy]=useState(false),[rows,setRows]=useState<Match[]>([]),[status,setStatus]=useState('');
 const cancelled=useRef(false);const mounted=useRef(true);const paused=useRef(false);
 const cancelWorker=useRef<((reason:Error)=>void)|null>(null);
 const stopWorker=(reason:Error)=>{const cancel=cancelWorker.current;cancelWorker.current=null;cancel?.(reason)};
 const [localPaused,setLocalPaused]=useState(false),[pace,setPace]=useState(()=>localStorage.getItem('modelvault.geometryPace')||'low');
 const paceRef=useRef(pace);
 const [progress,setProgress]=useState<{eligible:number;indexed:number;failed:number;pending:number;scanning:boolean}|null>(null);
 const [failures,setFailures]=useState<{location_id:number;name:string;path:string;message:string}[]>([]);
 const stats=async()=>{const p=await invoke<NonNullable<typeof progress>>('geometry_progress');if(mounted.current)setProgress(p)};
 const refresh=async()=>{const v=await invoke<Match[]>('geometry_matches');if(mounted.current)setRows(v);await stats();const e=await invoke<typeof failures>('geometry_failures');if(mounted.current)setFailures(e)};
 useEffect(()=>{mounted.current=true;void refresh().catch(e=>setStatus(String(e)));return()=>{mounted.current=false;cancelled.current=true;stopWorker(new Error('Geometry analysis stopped'))}},[]);
 const wait=async()=>{while(!cancelled.current){const global=await invoke<boolean>('background_paused');const scanning=(await invoke<{status:string}[]>('scan_jobs')).some(j=>j.status==='running'||j.status==='cancelling');if(!paused.current&&!global&&!scanning)return true;if(mounted.current)setStatus(paused.current?'Geometry analysis paused':global?'Waiting for background scheduling to resume':'Waiting for library scan to finish');await new Promise(r=>setTimeout(r,1000))}return false};
 const run=async()=>{if(!claimGeometry()){setStatus('Another geometry analysis is finishing. Try again after it stops.');return}setBusy(true);cancelled.current=false;paused.current=false;setLocalPaused(false);let processed=0,errors=0,uncached=0,cursor=0;try{
 while(!cancelled.current){if(!await wait())break;const batch=await invoke<Model[]>('geometry_candidates',{after:cursor});if(!batch.length)break;
 for(const m of batch){if(!await wait())break;cursor=m.location_id;try{
 const raw=await invoke<ArrayBuffer>('geometry_bytes',{locationId:m.location_id,sizeBytes:m.size_bytes,modifiedAt:m.modified_at});
 if(cancelled.current)break;
 const worker=new Worker(new URL('./GeometryAnalysis.worker.ts',import.meta.url),{type:'module'});
 const task=startGeometryWorker(worker,raw,m.format);
 cancelWorker.current=task.cancel;
 let result:GeometryAnalysisResult;
 try{result=await task.result}finally{if(cancelWorker.current===task.cancel)cancelWorker.current=null}
 if(cancelled.current)break;
 await invoke('save_geometry',{locationId:m.location_id,sizeBytes:m.size_bytes,modifiedAt:m.modified_at,format:m.format,...result});processed++;
 }catch(e){if(cancelled.current)break;errors++;const sourceSha256=e instanceof GeometryAnalysisError?e.sourceSha256:'';if(hasVerifiedGeometryHash(sourceSha256))await invoke('record_geometry_failure',{locationId:m.location_id,sizeBytes:m.size_bytes,modifiedAt:m.modified_at,format:m.format,sourceSha256,message:String(e)});else uncached++}
 if(mounted.current)setStatus(processed+' indexed, '+errors+' failed'+(uncached?' ('+uncached+' not cached; source SHA-256 unavailable)':''));await new Promise(r=>setTimeout(r,paceRef.current==='fast'?250:paceRef.current==='balanced'?1000:2500));
 }if(!cancelled.current)await stats()}
 if(mounted.current){await refresh();setStatus(processed+' indexed, '+errors+' failed'+(uncached?' ('+uncached+' not cached; source SHA-256 unavailable)':'')+(cancelled.current?' (cancelled)':' (complete)'))}
 }catch(e){if(mounted.current)setStatus(String(e))}finally{releaseGeometry();if(mounted.current){setBusy(false);setLocalPaused(false)}}};
 const hashes=[...new Set(rows.map(r=>r.fingerprint))];
 return <section className="panel"><h2>Approximate geometry candidates</h2><p>These normalized triangle-edge signatures are heuristic and separate from exact SHA-256 duplicates. Mirrored, retessellated or repeated-pattern models can share signatures or score highly. Every result requires manual review; similarity never merges assets or changes original files. Cached analysis is tied to a source-content SHA-256; source scans recheck analyzed files and invalidate changed content.</p><button disabled={busy} onClick={()=>void run()}>{busy?'Analyzing…':'Analyze geometry'}</button> <button disabled={!busy} onClick={()=>{paused.current=!paused.current;setLocalPaused(paused.current)}}>{localPaused?'Resume analysis':'Pause after current file'}</button> <button disabled={!busy} onClick={()=>{cancelled.current=true;stopWorker(Error('Geometry analysis cancelled'))}}>Cancel analysis</button> <label>Processing pace <select value={pace} onChange={e=>{setPace(e.target.value);paceRef.current=e.target.value;localStorage.setItem('modelvault.geometryPace',e.target.value)}}><option value="low">Low</option><option value="balanced">Balanced</option><option value="fast">Fast</option></select></label> <button disabled={busy} onClick={()=>void refresh().catch(e=>setStatus(String(e)))}>Refresh</button><p role="status">{status}</p>{progress&&<><p>{progress.indexed.toLocaleString()} / {progress.eligible.toLocaleString()} eligible models indexed · {progress.pending} pending · {progress.failed} failed</p><progress aria-label="Geometry indexing progress" value={progress.indexed+progress.failed} max={Math.max(1,progress.eligible)}/></>}<details><summary>Analysis diagnostics ({failures.length} shown)</summary><p>Failed unchanged files are skipped until explicitly retried. Changed files become eligible after rescanning.</p><button disabled={busy} onClick={()=>void invoke('retry_geometry_failures').then(refresh).catch(e=>setStatus(String(e)))}>Clear failures for retry</button>{failures.map(f=><p key={f.location_id}><strong>{f.name}</strong> · {f.path} — {f.message}</p>)}</details><ShapeSimilarity revision={rows}/><p>{hashes.length} candidate groups (up to 2,000 matching locations displayed)</p>{hashes.map(h=><div key={h}><h3>Approximate signature matches</h3><ReviewGroup choices={rows.filter(r=>r.fingerprint===h)} label="Approximate geometry signature — manual review required"/>{rows.filter(r=>r.fingerprint===h).map(m=><p key={m.location_id}>{m.format.toUpperCase()} · {m.path}</p>)}</div>)}</section>
}

type Similar={model:Model;score:number;same_signature:boolean};
type SimilarPage={matches:Similar[];examined:number;next_after:number|null};
function ShapeSimilarity({revision}:{revision:Match[]}){
 const [query,setQuery]=useState(''),[references,setReferences]=useState<Model[]>([]),[selected,setSelected]=useState<Model|null>(null),[minimum,setMinimum]=useState(80),[hits,setHits]=useState<Similar[]>([]),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[refAfter,setRefAfter]=useState(0),[moreRefs,setMoreRefs]=useState(false);
 const lookup=async(after=0)=>{const token=++generation.current;setBusy(true);try{const r=await invoke<Model[]>('geometry_references',{query,after});if(token!==generation.current)return;setReferences(r.slice(0,100));setRefAfter(r.length>100?r[99].location_id:0);setMoreRefs(r.length>100);setMessage(r.length?'Choose a reference model.':'No indexed models match. Analyze geometry first.')}catch(e){if(token===generation.current)setMessage(String(e))}finally{if(token===generation.current)setBusy(false)}};
 const generation=useRef(0);useEffect(()=>()=>{generation.current++},[]);
 useEffect(()=>{generation.current++;setBusy(false);setHits([]);setSelected(null);setReferences([]);setMoreRefs(false)},[revision]);
 const compare=async()=>{if(!selected)return;const token=++generation.current;setBusy(true);setHits([]);let after=0,examined=0,best:Similar[]=[];try{
 do{const page=await invoke<SimilarPage>('geometry_similar',{locationId:selected.location_id,after,minimum:minimum/100});if(token!==generation.current)break;examined+=page.examined;best=[...best,...page.matches].sort((a,b)=>b.score-a.score||a.model.location_id-b.model.location_id).slice(0,100);setHits(best);setMessage(examined+' indexed models compared');if(page.next_after===null)break;after=page.next_after;await new Promise(r=>setTimeout(r,20))}while(token===generation.current);
 }catch(e){if(token===generation.current)setMessage(String(e))}finally{if(token===generation.current)setBusy(false)}};
 return <details><summary>Find similar shapes</summary><p>Search the analyzed library for a reference model, then compare normalized triangle-edge distributions with area-weighted surface covariance moments. The combined score is a heuristic, not confidence or proof of matching geometry. It reduces sensitivity to uneven tessellation, while repeated patterns and other shape details still affect results.</p><div className="view-angles"><input aria-label="Reference model search" placeholder="Find analyzed model" disabled={busy} value={query} onChange={e=>setQuery(e.target.value)}/><button disabled={busy} onClick={()=>void lookup()}>Find reference</button><button disabled={busy||!moreRefs} onClick={()=>void lookup(refAfter)}>Next references</button><select aria-label="Reference model" disabled={busy} value={references.some(m=>m.location_id===selected?.location_id)?selected!.location_id:''} onChange={e=>{setSelected(references.find(m=>m.location_id===Number(e.target.value))??null);setHits([])}}><option value="">Select reference</option>{references.map(m=><option key={m.location_id} value={m.location_id}>{m.name} — {m.path}</option>)}</select></div>{selected&&<p>Reference: {selected.path}</p>}<label>Minimum similarity score: {minimum}% <input type="range" min="50" max="100" value={minimum} disabled={busy} onChange={e=>{setMinimum(Number(e.target.value));setHits([])}}/></label><button disabled={busy||!selected} onClick={()=>void compare()}>Find similar models</button><button disabled={!busy} onClick={()=>{generation.current++;setBusy(false);setMessage('Search cancelled. Partial results retained.')}}>Cancel search</button><p role="status">{message}</p>{hits.length>0&&<p>Top {hits.length} candidates, sorted by similarity score</p>}{hits.map(h=><div key={h.model.location_id} className="source"><div><strong>{h.model.name} — {(h.score*100).toFixed(1)}% similarity score</strong><small>{h.model.path}</small><small>{h.same_signature?'Same triangle signature':'Related distribution only'}</small>{selected&&<ReviewGroup choices={[selected,h.model]} label={(h.score*100).toFixed(1)+'% heuristic similarity — candidate only'}/>}</div></div>)}</details>
}
