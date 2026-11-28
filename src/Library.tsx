import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {Thumbnail,Viewer,supported} from './Preview';
type Job={id:number;source_id:number|null;status:string;discovered:number;errors:number};
type Model={id:number;name:string;path:string;format:string;size_bytes:number|null;modified_at:string|null;available:boolean};
type Library={total:number;models:Model[]};
export function ScanControls({sourceId}:{sourceId:number}){
 const [jobs,setJobs]=useState<Job[]>([]);const [error,setError]=useState('');
 useEffect(()=>{let live=true;const refresh=()=>invoke<Job[]>('scan_jobs').then(v=>{if(live)setJobs(v)}).catch(e=>{if(live)setError(String(e))});void refresh();const timer=setInterval(refresh,1500);return()=>{live=false;clearInterval(timer)}},[]);
 const job=jobs.find(j=>j.source_id===sourceId);const active=job?.status==='running'||job?.status==='cancelling';
 const action=async()=>{try{setError('');if(active)await invoke('cancel_scan',{id:job!.id});else await invoke('start_scan',{sourceId});setJobs(await invoke<Job[]>('scan_jobs'))}catch(e){setError(String(e))}};
 return <div><button className="secondary" disabled={job?.status==='cancelling'} onClick={()=>void action()}>{active?'Cancel':'Scan'}</button>{job&&<p>{job.status}: {job.discovered} files, {job.errors} errors</p>}{error&&<p role="alert">{error}</p>}</div>
}
export function IndexedLibrary(){
 const [data,setData]=useState<Library>({total:0,models:[]});const [offset,setOffset]=useState(0);const [gallery,setGallery]=useState(true);const [selected,setSelected]=useState<Model|null>(null);const [error,setError]=useState('');
 useEffect(()=>{let live=true;const refresh=()=>invoke<Library>('library_page',{offset}).then(v=>{if(live){setData(v);setError('')}}).catch(e=>{if(live)setError(String(e))});void refresh();const timer=setInterval(refresh,2000);return()=>{live=false;clearInterval(timer)}},[offset]);
 return <section className="panel"><div className="panel-head"><h2>Indexed models ({data.total})</h2><button className="secondary" onClick={()=>setGallery(!gallery)}>{gallery?"List view":"Gallery view"}</button></div>{selected&&<Viewer key={selected.id} model={selected} onClose={()=>setSelected(null)}/>}{error&&<p role="alert">{error}</p>}{data.models.length===0&&<p>No models on this page. Add a source and run a scan.</p>}<div className={gallery?"model-grid":"model-list"}>{data.models.map(m=><div className={gallery?"model-card":"source"} key={m.id}>{gallery&&<Thumbnail model={m}/>}<div><strong>{m.name}</strong><small>{m.path}</small><p>{m.format.toUpperCase()} · {m.size_bytes===null?'Unknown size':(m.size_bytes/1024).toFixed(1)+' KB'} · {m.available?'Available':'Missing'}</p><button className="secondary" disabled={!supported(m)} onClick={()=>setSelected(m)}>Preview</button></div></div>)}</div><button className="secondary" disabled={offset===0} onClick={()=>setOffset(Math.max(0,offset-100))}>Previous</button> <button className="secondary" disabled={offset+100>=data.total} onClick={()=>setOffset(offset+100)}>Next</button></section>
}
