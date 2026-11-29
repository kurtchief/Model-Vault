import {useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {displayPath} from './DisplayPath';
type Match={old_id:number;new_id:number;old_path:string;new_path:string;old_name:string;new_name:string;old_favorite:boolean;new_favorite:boolean};
export function RelocationReview(){
 const [rows,setRows]=useState<Match[]>([]);const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [loaded,setLoaded]=useState(false);
 async function refresh(){setBusy(true);setError('');try{setRows(await invoke<Match[]>('relocation_matches',{after:0}));setLoaded(true)}catch(e){setError(String(e))}finally{setBusy(false)}}
 return <section className="panel"><h2>Possible relocated models</h2><p>Compare unavailable catalog entries with available files having the same stored content fingerprint. Scan both sources first. Matches are suggestions, not proof of relocation.</p><button disabled={busy} onClick={()=>void refresh()}>{busy?'Checking…':'Find possible relocations'}</button>{error&&<p role="alert">{error}</p>}{loaded&&!rows.length&&<p>No matching unavailable entries found.</p>}{rows.length>200&&<p>Showing first 200 matches. Additional matches exist.</p>}{rows.slice(0,200).map(r=><div className="panel" key={r.old_id+':'+r.new_id}><strong>{r.old_name} {r.old_favorite?'★':''}</strong><p>Previous: {displayPath(r.old_path)}</p><strong>{r.new_name} {r.new_favorite?'★':''}</strong><p>Available: {displayPath(r.new_path)}</p></div>)}<p>Read-only review. No metadata or physical files are changed here.</p></section>
}
