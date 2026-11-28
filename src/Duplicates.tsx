import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
type Duplicate={hash:string;id:number;name:string;path:string;size_bytes:number};
type Report={hashed:number;errors:string[];cancelled:boolean};
export function Duplicates(){
 const [rows,setRows]=useState<Duplicate[]>([]);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [report,setReport]=useState<Report|null>(null);
 const refresh=()=>invoke<Duplicate[]>('duplicate_groups').then(setRows).catch(e=>setError(String(e)));
 useEffect(()=>{void refresh()},[]);
 const run=async()=>{setBusy(true);setError('');try{setReport(await invoke<Report>('hash_duplicates'));await refresh()}catch(e){setError(String(e))}finally{setBusy(false)}};
 const hashes=[...new Set(rows.map(r=>r.hash))];
 return <section className="panel"><h2>Exact duplicates ({hashes.length} groups)</h2><p>Rescan sources before hashing. Matching SHA-256 hashes identify identical file content, not necessarily equivalent geometry. No files are removed.</p><button disabled={busy} onClick={()=>void run()}>{busy?'Hashing…':'Find duplicates'}</button> <button className="secondary" disabled={!busy} onClick={()=>void invoke('cancel_hash').catch(e=>setError(String(e)))}>Cancel</button> <button className="secondary" onClick={()=>void refresh()}>Refresh</button>{error&&<p role="alert">{error}</p>}{report&&<div><p>{report.hashed} files hashed {report.cancelled?'(cancelled)':''}</p>{report.errors.map((e,i)=><p key={i}>{e}</p>)}</div>}{hashes.map(h=><section className="panel" key={h}><h3>{rows.filter(r=>r.hash===h).length} identical files</h3><small>{h}</small>{rows.filter(r=>r.hash===h).map(r=><div className="source" key={r.id}><div><strong>{r.name}</strong><small>{r.path}</small><p>{r.size_bytes.toLocaleString()} bytes</p></div></div>)}</section>)}</section>
}
type Entry={index:number;name:string;size:number;safe:boolean;model:boolean};
export function ArchiveInspector({id,onClose}:{id:number;onClose:()=>void}){
 const [entries,setEntries]=useState<Entry[]>([]);const [message,setMessage]=useState('Loading archive…');const [busy,setBusy]=useState(false);
 useEffect(()=>{let live=true;invoke<Entry[]>('inspect_archive',{id}).then(v=>{if(live){setEntries(v);setMessage(v.length+' entries')}}).catch(e=>{if(live)setMessage(String(e))});return()=>{live=false}},[id]);
 const extract=async(index:number)=>{setBusy(true);try{setMessage('Extracted copy: '+await invoke<string>('extract_archive_entry',{id,index}))}catch(e){setMessage(String(e))}finally{setBusy(false)}};
 return <section className="panel"><h2>ZIP archive contents</h2><button className="secondary" onClick={onClose}>Close</button><p>{message}</p>{entries.map(e=><div className="source" key={e.index}><div><strong>{e.name}</strong><small>{e.size.toLocaleString()} bytes · {e.model?'Model':'Other file'} · {e.safe?'Eligible path':'Blocked'}</small></div><button disabled={busy||!e.safe||!e.model} onClick={()=>void extract(e.index)}>Extract copy</button></div>)}</section>
}
