import {useState,useEffect} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {displayPath} from './DisplayPath';
type Match={old_id:number;new_id:number;old_path:string;new_path:string;old_name:string;new_name:string;old_favorite:boolean;new_favorite:boolean};
export function RelocationReview(){
 const [rows,setRows]=useState<Match[]>([]);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [loaded,setLoaded]=useState(false);
 async function refresh(){setBusy(true);setError('');try{setRows(await invoke<Match[]>('relocation_matches',{after:0}));setLoaded(true)}catch(e){setError(String(e))}finally{setBusy(false)}}
 return <section className="panel"><RelocationHistory/><h2>Possible relocated models</h2><p>Compare unavailable catalog entries with available files having the same stored content fingerprint. Scan both sources first. Matches are suggestions, not proof of relocation.</p><button disabled={busy} onClick={()=>void refresh()}>{busy?'Checking…':'Find possible relocations'}</button>{error&&<p role="alert">{error}</p>}{loaded&&!rows.length&&<p>No matching unavailable entries found.</p>}{rows.length>200&&<p>Showing first 200 matches. Additional matches exist.</p>}{rows.slice(0,200).map(r=><div className="panel" key={r.old_id+':'+r.new_id}><strong>{r.old_name} {r.old_favorite?'★':''}</strong><p>Previous: {displayPath(r.old_path)}</p><strong>{r.new_name} {r.new_favorite?'★':''}</strong><p>Available: {displayPath(r.new_path)}</p></div>)}<p>Read-only review. No metadata or physical files are changed here.</p></section>
}

type History={id:number;asset_id:number;old_path:string;new_path:string;created_at:string};
function RelocationHistory(){
 const [enabled,setEnabled]=useState<boolean|null>(null);const [rows,setRows]=useState<History[]>([]);const [error,setError]=useState('');const [busy,setBusy]=useState(false);
 const load=async(before:number|null=null)=>{setBusy(true);try{setRows(await invoke<History[]>('relocation_history',{before}));setError('')}catch(e){setError(String(e))}finally{setBusy(false)}};
 useEffect(()=>{void invoke<boolean>('fingerprinting_enabled').then(setEnabled).catch(e=>setError(String(e)));void load()},[]);
 return <div className="panel"><h2>Relocation tracking</h2><label><input type="checkbox" checked={enabled===true} disabled={enabled===null||busy} onChange={e=>{const value=e.target.checked;setBusy(true);void invoke('set_fingerprinting',{value}).then(()=>setEnabled(value)).catch(e=>setError(String(e))).finally(()=>setBusy(false))}}/> Fingerprint models during scans</label><p>Changes apply to the next scan. Disabling fingerprinting reduces disk reads but disables automatic content-based relocation during scans. Existing hashes are retained for review.</p><h3>Relocation history</h3><button disabled={busy} onClick={()=>void load()}>Refresh latest</button><button disabled={busy||rows.length<100} onClick={()=>void load(rows[rows.length-1].id)}>Older entries</button>{error&&<p role="alert">{error}</p>}{!rows.length&&<p>No recorded relocations on this page.</p>}{rows.map(r=><div key={r.id}><strong>Asset #{r.asset_id}</strong> <small>{r.created_at} UTC</small><p>From: {displayPath(r.old_path)}<br/>To: {displayPath(r.new_path)}</p></div>)}</div>
}
