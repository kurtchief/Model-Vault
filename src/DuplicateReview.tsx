import {useState,useEffect} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {Thumbnail,Viewer,supported,type PreviewModel} from './Preview';
import {displayPath} from './DisplayPath';
export type ReviewChoice={location_id:number;name:string;path:string};
type Detail=ReviewChoice&PreviewModel&{hash:string|null;favorite:boolean;description:string;notes:string;preview_safe:boolean};
export function DuplicateReview({choices,label}:{choices:ReviewChoice[];label:string}){
 const [left,setLeft]=useState(choices[0]?.location_id??0),[right,setRight]=useState(choices[1]?.location_id??0),[details,setDetails]=useState<Detail[]>([]),[error,setError]=useState(''),[preview,setPreview]=useState<Detail|null>(null);
 useEffect(()=>{let live=true;setDetails([]);setPreview(null);setError('');if(left&&right&&left!==right)void invoke<Detail[]>('duplicate_review_details',{locationIds:[left,right]}).then(v=>{if(live)setDetails(v)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[left,right]);
 const select=(value:number,other:number,change:(id:number)=>void,title:string)=><label>{title}<select aria-label={title} value={value} onChange={e=>change(Number(e.target.value))} style={{width:'100%'}}>{choices.map(m=><option key={m.location_id} value={m.location_id} disabled={m.location_id===other}>{m.name} — {displayPath(m.path)}</option>)}</select></label>;
 return <section className="panel"><h3>Compare models</h3><p>{label}. Review file details and previews before making decisions. No files or metadata are changed.</p><div style={{display:'grid',gridTemplateColumns:'repeat(2,minmax(0,1fr))',gap:12}}>{select(left,right,setLeft,'Left model')}{select(right,left,setRight,'Right model')}{details.map(m=><div className="model-card" key={m.location_id} style={{minWidth:0,overflowWrap:'anywhere'}}><strong>{m.name}</strong>{m.preview_safe&&supported(m)?<><Thumbnail model={m}/><button onClick={()=>setPreview(m)}>Open 3D preview</button></>:<p>Preview unavailable for this location.</p>}<small>{displayPath(m.path)}</small><p>{m.format.toUpperCase()} · {m.size_bytes===null?'Unknown size':m.size_bytes.toLocaleString()+' bytes'} · {m.available?'Available':'Missing'}</p><p>Modified: {m.modified_at??'Unknown'} · {m.favorite?'Favorite':'Not favorite'}</p><small>SHA-256: {m.hash??'Not hashed'}</small><p>Description: {m.description||'None'}</p><p>Notes: {m.notes||'None'}</p></div>)}</div>{error&&<p role="alert">{error}</p>}{details.length===2&&<p>Indexed file hashes: {details.every(m=>m.hash)?details[0].hash===details[1].hash?'Match':'Different':'Not available for both'}</p>}{preview&&<Viewer key={preview.location_id} model={preview} onClose={()=>setPreview(null)}/>}</section>
}
export function ReviewGroup({choices,label}:{choices:ReviewChoice[];label:string}){
 const [open,setOpen]=useState(false);
 return <><button className="secondary" disabled={choices.length<2} onClick={()=>setOpen(v=>!v)}>{open?'Close comparison':'Compare side by side'}</button>{open&&<DuplicateReview choices={choices} label={label}/>}</>
}
