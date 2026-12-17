import {geometryActive} from './AnalysisActivity';
import {previewMembers,type Entry} from './ArchivePreview';
import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {backgroundThumbnailSupported} from './ThumbnailGeometry';
import {workerSourceBytes} from './ThumbnailGeometry';
import {glbBackgroundUnsupportedReason} from './GltfResources';
import {thumbnail,type PreviewModel} from './Preview';
import {archiveBackgroundThumbnailKey,thumbnailKey} from './ThumbnailCacheKey';
type Candidate=PreviewModel & {location_id:number;cache_key:string};
type Status={enabled:boolean;running:boolean;processed:number;failed:number;message:string};
let state:Status={enabled:localStorage.getItem('modelvault.backgroundThumbnails')==='true',running:false,processed:0,failed:0,message:'Ready'};
const listeners=new Set<()=>void>();
function update(p:Partial<Status>){state={...state,...p};listeners.forEach(fn=>fn())}
type Pace='low'|'balanced'|'fast';
function pace():Pace{const v=localStorage.getItem('modelvault.thumbnailPace');return v==='balanced'||v==='fast'?v:'low'}
const delays:Record<Pace,number>={low:2500,balanced:1000,fast:250};
let generation=0;
let active=false;
let activeArchiveIndexRequest:string|null=null;
const deferredGlb=new Set<string>();
function deferGlb(key:string){deferredGlb.add(key);if(deferredGlb.size>512)deferredGlb.delete(deferredGlb.values().next().value!)}
async function backgroundSource(model:Candidate,key:string,cacheChecked=false):Promise<ArrayBuffer|undefined|null>{
 if(model.format.toLowerCase()!=='glb')return undefined;
 if(deferredGlb.has(key))return null;
 if(!cacheChecked&&await invoke<string|null>('cached_thumbnail',{id:model.id,key}))return undefined;
 const raw=await workerSourceBytes(model);
 try{if(glbBackgroundUnsupportedReason(raw)){deferGlb(key);return null}}
 catch{/* Let the normal parser record malformed GLB files as failed jobs. */}
 return raw;
}
function cancelActiveArchiveIndex(){const requestId=activeArchiveIndexRequest;activeArchiveIndexRequest=null;if(requestId)void invoke<boolean>('cancel_archive_index',{requestId}).catch(()=>{})}
function enabled(value:boolean){localStorage.setItem('modelvault.backgroundThumbnails',String(value));generation++;cancelActiveArchiveIndex();update({enabled:value,message:value?'Waiting to process':'Paused'});if(value)void sweep()}
async function scanning(){return (await invoke<{status:string}[]>('scan_jobs')).some(j=>j.status==='running'||j.status==='cancelling')}
async function sweep(){
 if(active||!state.enabled||geometryActive())return;
 active=true;const token=generation;const live=()=>state.enabled&&generation===token;
 update({running:true,message:'Checking library'});
 try{
  let cursor=0;let archives=false;
  while(live()){
   if(geometryActive()||await invoke<boolean>('background_paused')||await scanning()){update({message:'Waiting for scans or background scheduling resume'});break}
   const [,bytes,limit]=await invoke<[number,number,number]>('thumbnail_cache_stats');
   if(!live())break;
   if(bytes>=limit*1048576*.9){update({message:'Cache near capacity; increase limit to continue'});break}
    const rows=archives?await invoke<Candidate[]>('archive_thumbnail_candidates',{after:cursor}):await invoke<Candidate[]>('thumbnail_candidates',{after:cursor});
   if(!rows.length){if(!archives&&localStorage.getItem('modelvault.archiveThumbnails')==='true'){archives=true;cursor=0;continue}update({message:'Library pass complete'});break}
   for (const model of rows) {
    if (!live() || geometryActive()) break;
    if (await invoke<boolean>('background_paused')) { update({message:'Background scheduling paused'}); return; }
    let resultKey=model.cache_key;
    try {
     if (archives) {
      const requestId=window.crypto.randomUUID();
      activeArchiveIndexRequest=requestId;
      let indexed:Entry[];
      try{indexed=await invoke<Entry[]>('cached_archive_members',{id:model.id,requestId})}
      finally{if(activeArchiveIndexRequest===requestId)activeArchiveIndexRequest=null}
      const sourceHash=indexed.find(entry=>entry.source_sha256)?.source_sha256;
      if (sourceHash) resultKey=archiveBackgroundThumbnailKey(model.location_id,model.id,model.format,sourceHash);
      const members=previewMembers(indexed).filter(e=>backgroundThumbnailSupported(e.name.split('.').pop()!.toLowerCase()));
      for (const e of members) {
       if (!live() || geometryActive() || await invoke<boolean>('background_paused') || await scanning()) return;
       const [,bytes,limit]=await invoke<[number,number,number]>('thumbnail_cache_stats');
       if (bytes>=limit*1048576*.9) { update({message:'Cache near capacity'}); return; }
       const member={...model,name:e.name,format:e.name.split('.').pop()!.toLowerCase(),size_bytes:e.size,archiveIndex:e.index,archiveSourceHash:e.source_sha256};
       const key=thumbnailKey(member);
       if (!await invoke<string|null>('cached_thumbnail',{id:model.id,key})) {
        const source=await backgroundSource(member,key,true);
        if(source===null){update({message:'GLB previews with external resources or BasisU textures are deferred to the visible model viewer'});continue}
        const data=await thumbnail(member,live,()=>false,source);
        if (live()) await invoke('cache_thumbnail',{id:model.id,key,data});
       }
       await new Promise(r=>setTimeout(r,delays[pace()]));
      }
     } else {
      if (!backgroundThumbnailSupported(model.format)) { cursor=model.location_id; continue; }
      const source=await backgroundSource(model,model.cache_key);
      if(source===null){update({message:'GLB previews with external resources or BasisU textures are deferred to the visible model viewer'});cursor=model.location_id;continue}
      const data=await thumbnail(model,live,()=>false,source);
      if (live()) await invoke('cache_thumbnail',{id:model.id,key:model.cache_key,data});
     }
     if (live()) {
      await invoke('record_thumbnail_result',{locationId:model.location_id,key:resultKey,error:null});
      update({processed:state.processed+1});
     }
    } catch(e) {
     if (live()) {
      await invoke('record_thumbnail_result',{locationId:model.location_id,key:resultKey,error:String(e)});
      update({failed:state.failed+1,message:String(e)});
     }
    }
    cursor=model.location_id;
    await new Promise(r=>setTimeout(r,delays[pace()]));
   }
  }
 }catch(e){if(live())update({message:String(e)})}
 finally{active=false;update({running:false});if(state.enabled&&generation!==token)void sweep()}
}
export function BackgroundThumbnailService(){useEffect(()=>{void sweep();const timer=setInterval(()=>void sweep(),300000);return()=>{clearInterval(timer);cancelActiveArchiveIndex()}},[]);return null}
export function BackgroundThumbnailSettings(){const [archiveEnabled,setArchiveEnabled]=useState(()=>localStorage.getItem('modelvault.archiveThumbnails')==='true');const [profile,setProfile]=useState<Pace>(pace);const [,render]=useState(0);const [failures,setFailures]=useState<{location_id:number;name:string;attempts:number;error:string}[]>([]);const [error,setError]=useState('');const refresh=()=>void invoke<typeof failures>('thumbnail_failures').then(setFailures).catch(e=>setError(String(e)));useEffect(refresh,[]);useEffect(()=>{const fn=()=>render(v=>v+1);listeners.add(fn);return()=>{listeners.delete(fn)}},[]);return <section className="panel"><h2>Background thumbnails</h2><p>Generate previews across indexed folders while ModelVault is open. Visible models retain priority.</p><label><input type="checkbox" checked={state.enabled} onChange={e=>enabled(e.target.checked)}/> Enable background generation</label><label><input type="checkbox" checked={archiveEnabled} onChange={e=>{setArchiveEnabled(e.target.checked);localStorage.setItem('modelvault.archiveThumbnails',String(e.target.checked));generation++;cancelActiveArchiveIndex();if(state.enabled)void sweep()}}/> Include archive previews (up to four models per archive)</label><label>Thumbnail processing pace <select value={profile} onChange={e=>{const v=e.target.value as Pace;localStorage.setItem('modelvault.thumbnailPace',v);setProfile(v)}}><option value="low">Low</option><option value="balanced">Balanced</option><option value="fast">Fast</option></select></label><p>Adjusts the delay between background thumbnail jobs; interactive previews retain priority.</p><p role="status">{state.running?'Processing · ':''}{state.message}</p><p>{state.processed.toLocaleString()} processed this session · {state.failed.toLocaleString()} failed attempts</p><button disabled={!state.enabled||state.running} onClick={()=>{update({processed:0,failed:0});void sweep()}}>Check library now</button><p>Background generation uses STL, PLY, OFF, 3MF, AMF and self-contained GLB geometry. GLB files with external resources or BasisU textures are deferred to visible previews. The bounded 3MF and AMF worker parsers preserve mesh geometry with a default material, without applying model material or texture colors. Filesystem OBJ, glTF and FBX previews render on demand with supported sidecars. Archive OBJ previews are also generated on demand. Cached previews are reused. Failed jobs retry after five minutes, up to three attempts.</p><div className="view-angles"><button onClick={refresh}>Refresh failures</button><button disabled={state.running} onClick={()=>void invoke('retry_thumbnails').then(()=>{refresh();void sweep()}).catch(e=>setError(String(e)))}>Retry failed thumbnails</button></div>{error&&<p role="alert">{error}</p>}{failures.length>0&&<details><summary>Failed thumbnails (up to 100)</summary>{failures.map(f=><p key={f.location_id}><strong>{f.name}</strong> · {f.attempts} attempts — {f.error}</p>)}</details>}</section>}
