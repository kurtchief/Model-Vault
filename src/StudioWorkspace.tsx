import {useEffect, useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {save} from '@tauri-apps/plugin-dialog';
import {Printing} from './Printing';
import {BackgroundActivity} from './BackgroundActivity';

type Health={api_version:number;worker_ready:boolean;devices:{id:string;kind:string}[];operations:string[];generation_available:boolean};
type Job={id:string;status:string;progress:number;request:{operation:string;sha256:string};result:{sha256?:string;triangles?:number;degenerate_triangles?:number}|null;error:string|null;events:{message:string;at:number}[]};
type Model={id:number;name:string;format:string;available:boolean};
const sections=['AI Studio','Model Workshop','Printing Studio','Automation Studio','Processing Center'] as const;
type Section=typeof sections[number];

export function validStudioTransform(scale:number,translation:number[]):boolean {
 return Number.isFinite(scale)&&scale>0&&scale<=1_000_000&&translation.length===3&&translation.every(v=>Number.isFinite(v)&&Math.abs(v)<=1_000_000);
}

export function StudioWorkspace(){
 const [section,setSection]=useState<Section>('AI Studio');
 const [token,setToken]=useState('');
 const [connected,setConnected]=useState(false);
 const [health,setHealth]=useState<Health|null>(null);
 const [jobs,setJobs]=useState<Job[]>([]);
 const [error,setError]=useState('');
 const [notice,setNotice]=useState('');
 const [busy,setBusy]=useState(false);
 const [query,setQuery]=useState('');
 const [models,setModels]=useState<Model[]>([]);
 const [selected,setSelected]=useState('');
 const [scale,setScale]=useState(1);
 const [translation,setTranslation]=useState([0,0,0]);

 async function refreshJobs(){
  const result=await invoke<{jobs:Job[]}>('studio_status',{token,listJobs:true});
  setJobs(result.jobs);
 }
 useEffect(()=>{
  if(!connected)return;
  let live=true,busyPoll=false;
  const poll=async()=>{if(busyPoll)return;busyPoll=true;try{
   const result=await invoke<{jobs:Job[]}>('studio_status',{token,listJobs:true});
   if(live)setJobs(result.jobs);
  }catch(e){if(live)setError(String(e))}finally{busyPoll=false}};
  void poll();const timer=setInterval(()=>void poll(),3000);
  return()=>{live=false;clearInterval(timer)};
 },[connected,token]);

 async function connect(){setBusy(true);setError('');try{
  const h=await invoke<Health>('studio_status',{token,listJobs:false});
  if(h.api_version!==1||!h.worker_ready)throw Error('Studio worker is not ready');
  setHealth(h);setConnected(true);
 }catch(e){setError(String(e))}finally{setBusy(false)}}
 async function search(){setBusy(true);setError('');try{
  const result=await invoke<{models:Model[]}>('search_library',{offset:0,pageSize:200,filters:{query,format:'stl',availability:'available',archives:'hide'}});
  setModels(result.models);setSelected('');
 }catch(e){setError(String(e))}finally{setBusy(false)}}
 async function submit(operation:'analyze_stl'|'transform_stl'){
  if(!connected||!selected||!validStudioTransform(scale,translation))return;
  if(!confirm('Send a copy of this model to the local Studio service? The original will remain unchanged.'))return;
  setBusy(true);setError('');try{
   await invoke('studio_submit',{token,assetId:Number(selected),operation,scale:operation==='analyze_stl'?1:scale,translation:operation==='analyze_stl'?[0,0,0]:translation});
   await refreshJobs();setSection('Processing Center');
  }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function action(id:string,action:'cancel'|'retry'|'resume'){
  setError('');try{await invoke('studio_job_action',{token,jobId:id,action});await refreshJobs()}catch(e){setError(String(e))}
 }
 async function exportJob(id:string,importToLibrary:boolean){try{
  setNotice('');setError('');
  const destination=await save({defaultPath:'studio-result.stl',filters:[{name:'STL',extensions:['stl']}]});
  if(typeof destination==='string'){
   await invoke('studio_export',{token,jobId:id,destination,import:importToLibrary});
   setNotice(importToLibrary?'STL saved and linked to its source in the library.':'STL copy saved.');
  }
 }catch(e){setError(String(e))}}

 return <section className="panel"><h2>Meshory Studio</h2>
  <nav aria-label="Studio sections" className="view-angles">{sections.map(s=><button key={s} aria-current={section===s?'page':undefined} className={section===s?'':'secondary'} onClick={()=>setSection(s)}>{s}</button>)}</nav>
  {!connected?<form onSubmit={e=>{e.preventDefault();void connect()}}><h3>Connect local processing service</h3><p>The library remains available while Studio is offline. Start the service on 127.0.0.1:8765 and enter its session token.</p>
   <label>Service token<input type="password" autoComplete="off" value={token} onChange={e=>setToken(e.target.value)} minLength={32} required/></label><button disabled={busy}>Connect</button></form>:
   <div className="view-angles"><span className="pill">Local CPU worker connected</span><button className="secondary" onClick={()=>{setConnected(false);setToken('');setHealth(null);setJobs([])}}>Disconnect</button></div>}
  {error&&<p role="alert">{error}</p>}
  {notice&&<p role="status">{notice}</p>}
  {section==='AI Studio'&&<><h3>Generation capabilities</h3><p>{health?.generation_available?'Generation provider available.':'No generation provider is available in this service version.'}</p><p>Image, text and sketch generation require an installed and approved engine.</p></>}
  {section==='Model Workshop'&&<><h3>Binary STL analysis and transform</h3><form onSubmit={e=>{e.preventDefault();void search()}}><label>Search indexed STL models<input value={query} onChange={e=>setQuery(e.target.value)}/></label><button disabled={busy}>Search</button></form>
   <label>Model<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select a model</option>{models.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
   <label>Uniform scale<input type="number" min="0.000001" max="1000000" step="any" value={scale} onChange={e=>setScale(Number(e.target.value))}/></label>
   {['X','Y','Z'].map((axis,i)=><label key={axis}>Translation {axis}<input type="number" min="-1000000" max="1000000" step="any" value={translation[i]} onChange={e=>setTranslation(old=>old.map((v,j)=>j===i?Number(e.target.value):v))}/></label>)}
   <div className="view-angles"><button disabled={!connected||!selected||busy} onClick={()=>void submit('analyze_stl')}>Analyze</button><button disabled={!connected||!selected||busy||!validStudioTransform(scale,translation)} onClick={()=>void submit('transform_stl')}>Create transformed copy</button></div></>}
  {section==='Printing Studio'&&<Printing/>}
  {section==='Automation Studio'&&<><h3>Automation</h3><p>Workflow editing is not available yet.</p></>}
  {section==='Processing Center'&&<><h3>Studio jobs</h3>{!connected&&<p>Connect to view service jobs.</p>}{connected&&!jobs.length&&<p>No Studio jobs yet.</p>}
   {jobs.map(j=><article className="panel" key={j.id}><strong>{j.request.operation} · {j.status}</strong><progress max={1} value={j.progress}/>
    {j.error&&<p role="alert">{j.error}</p>}{j.result?.triangles!==undefined&&<p>{j.result.triangles.toLocaleString()} triangles · {j.result.degenerate_triangles} degenerate</p>}
    <div className="view-angles">{['queued','running'].includes(j.status)&&<button onClick={()=>void action(j.id,'cancel')}>Cancel</button>}
    {j.status==='interrupted'&&<button onClick={()=>void action(j.id,'resume')}>Resume</button>}
    {['failed','cancelled','interrupted'].includes(j.status)&&<button onClick={()=>void action(j.id,'retry')}>Retry</button>}
    {j.status==='completed'&&j.result?.sha256&&<><button onClick={()=>void exportJob(j.id,false)}>Save STL copy</button><button onClick={()=>void exportJob(j.id,true)}>Save and import to library</button></>}</div>
    <details><summary>Job events</summary>{j.events.map((e,i)=><p key={i}>{new Date(e.at*1000).toLocaleString()} · {e.message}</p>)}</details></article>)}
   <BackgroundActivity/></>}
 </section>
}
