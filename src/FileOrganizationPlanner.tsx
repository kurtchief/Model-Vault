import {open} from '@tauri-apps/plugin-dialog';
import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';

type Project={id:number;name:string;description:string;instructions:string;source_url:string;status:string};
type Item={asset_id:number;name:string;source_path:string|null;destination_path:string|null;size_bytes:number|null;status:string;detail:string};
type Plan={destination_root:string;project:string|null;items:Item[];ready:number;blocked:number};

export function FileOrganizationPlanner({ids,onClose}:{ids:number[];onClose:()=>void}){
 const [root,setRoot]=useState(''),[projects,setProjects]=useState<Project[]>([]),[project,setProject]=useState(''),[plan,setPlan]=useState<Plan|null>(null),[busy,setBusy]=useState(false),[message,setMessage]=useState('');
 useEffect(()=>{let live=true;void invoke<Project[]>('list_model_sets').then(v=>{if(live)setProjects(v)}).catch(e=>{if(live)setMessage(String(e))});return()=>{live=false}},[]);
 useEffect(()=>{setPlan(null)},[ids.join(',')]);
 const chooseRoot=async()=>{try{const path=await open({directory:true,multiple:false});if(typeof path==='string'){setRoot(path);setPlan(null)}}catch(e){setMessage(String(e))}};
 const preview=async()=>{setBusy(true);setMessage('');setPlan(null);try{const result=await invoke<Plan>('preview_file_organization',{ids,destinationRoot:root,projectId:Number(project)||null});setPlan(result);setMessage('Read-only plan ready. No files were changed.')}catch(e){setMessage(String(e))}finally{setBusy(false)}};
 return <section className="panel"><h3>Read-only file organization plan</h3><p>This previews copy destinations only. It does not create folders, copy files, overwrite files, or delete originals. Recheck the plan before any later operation.</p><div className="view-angles"><label>Existing destination folder <input aria-label="Destination folder" value={root} onChange={e=>{setRoot(e.target.value);setPlan(null)}}/></label><button type="button" className="secondary" onClick={()=>void chooseRoot()}>Choose folder…</button><label>Grouping <select value={project} onChange={e=>{setProject(e.target.value);setPlan(null)}}><option value="">Flat folder</option>{projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><button disabled={busy||!root.trim()||!ids.length||ids.length>100} onClick={()=>void preview()}>{busy?'Checking…':`Preview ${ids.length} selected`}</button><button className="secondary" onClick={onClose}>Close plan</button></div>{ids.length>100&&<p role="alert">Select 100 or fewer models for one plan.</p>}<p role="status">{message}</p>{plan&&<><p>{plan.ready} ready · {plan.blocked} need review · {plan.project?`Project folder: ${plan.project}`:'Flat folder'} · {plan.destination_root}</p><div className="model-list">{plan.items.map(item=><article className="source" key={item.asset_id}><div><strong>{item.name}</strong><small>#{item.asset_id} · {item.status}{item.detail?` · ${item.detail}`:''}</small>{item.source_path&&<small>Source: {item.source_path}</small>}{item.destination_path&&<small>Proposed: {item.destination_path}</small>}</div></article>)}</div></>}</section>
}
