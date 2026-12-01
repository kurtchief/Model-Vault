import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {displayPath} from './DisplayPath';
function Branch({id,path,label,select,selected}:{id:number;path:string|null;label:string;select:(id:number,path:string)=>void;selected:string}){
 const [open,setOpen]=useState(false),[children,setChildren]=useState<string[]>([]),[error,setError]=useState('');
 useEffect(()=>{if(!open)return;let live=true;void invoke<string[]>('folder_children',{sourceId:id,parent:path}).then(v=>{if(live)setChildren(v)}).catch(e=>{if(live)setError(String(e))});return()=>{live=false}},[open,id,path]);
 return <div style={{paddingLeft:12}}><button aria-label={open?'Collapse folder':'Expand folder'} onClick={()=>setOpen(v=>!v)}>{open?'−':'+'}</button> <button aria-pressed={selected===(path??'')} onClick={()=>select(id,path??'')}>{label}</button>{open&&<>{error&&<small role="alert">{error}</small>}{children.map(p=><Branch key={p} id={id} path={p} label={p.split('/').filter(Boolean).pop()??p} select={select} selected={selected}/>)}</>}</div>
}
export function FolderTree({sources,selected,select}:{sources:{id:number;path:string}[];selected:string;select:(id:number|null,path:string)=>void}){return <details className="library-folders"><summary>Folders</summary><button onClick={()=>select(null,'')}>All folders</button>{sources.map(s=><Branch key={s.id} id={s.id} path={null} label={displayPath(s.path)} select={select} selected={selected}/>)}</details>}
