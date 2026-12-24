import {useEffect,useRef,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {listen} from '@tauri-apps/api/event';

type ArchiveMatch={archive_path:string;member:string;other_path:string;other_member:string|null;sha256:string;size_bytes:number};
type ArchiveReport={hashed:number;skipped:number;errors:string[];next_after:number|null};
type ArchiveDuplicateProgress={request_id:string;completed_members:number;current_member:string;member_bytes:number;member_size:number;member_complete:boolean};

export function ArchiveDuplicateReview(){
 const [rows,setRows]=useState<ArchiveMatch[]>([]),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[progress,setProgress]=useState<ArchiveDuplicateProgress|null>(null);
 const stop=useRef(false),activeRequest=useRef<string|null>(null);
 useEffect(()=>{
  let live=true;let unlisten:(()=>void)|undefined;
  void listen<ArchiveDuplicateProgress>('archive-duplicate-progress',event=>{
   if(activeRequest.current===event.payload.request_id)setProgress(event.payload);
  }).then(stopListening=>{if(live)unlisten=stopListening;else stopListening()});
  return()=>{live=false;unlisten?.()};
 },[]);
 useEffect(()=>()=>{
  stop.current=true;
  const requestId=activeRequest.current;
  if(requestId)void invoke('cancel_archive_member_hashes',{requestId}).catch(()=>{});
 },[]);
 const refresh=async()=>setRows(await invoke<ArchiveMatch[]>('archive_duplicate_matches'));
 const cancel=()=>{
  stop.current=true;
  const requestId=activeRequest.current;
  if(!requestId){setMessage('Analysis will stop before the next archive.');return}
  setMessage('Cancelling the active archive…');
  void invoke<boolean>('cancel_archive_member_hashes',{requestId}).then(cancelled=>{
   if(!cancelled)setMessage('The active archive finished before cancellation. Analysis will stop before the next archive.');
  }).catch(error=>setMessage(String(error)));
 };
 const run=async()=>{
  stop.current=false;setBusy(true);setProgress(null);let after=0,hashed=0,skipped=0,errors:string[]=[];
  try{
   while(!stop.current){
    const requestId=window.crypto.randomUUID();activeRequest.current=requestId;setProgress(null);
    let result:ArchiveReport;
    try{result=await invoke<ArchiveReport>('hash_archive_members',{after,requestId})}
    finally{if(activeRequest.current===requestId){activeRequest.current=null;setProgress(null)}}
    hashed+=result.hashed;skipped+=result.skipped;errors=[...errors,...result.errors].slice(-10);
    setMessage(hashed+' members hashed, '+skipped+' cached. '+errors.join(' | '));
    if(result.next_after===null)break;
    after=result.next_after;await new Promise(resolve=>setTimeout(resolve,100));
   }
   await refresh();
   if(stop.current)setMessage('Analysis stopped. Completed archives remain available, and the active archive published no partial hashes.');
  }catch(error){
   if(stop.current){
    await refresh().catch(()=>{});
    setMessage('Analysis stopped. Completed archives remain available, and the active archive published no partial hashes.');
   }else setMessage(String(error));
  }finally{activeRequest.current=null;setProgress(null);setBusy(false)}
 };
 return <section className="panel"><h2>Archive content duplicates</h2><p>Compare exact model bytes inside ZIP, 7z and RAR with indexed file hashes and other archive members. Run exact duplicate hashing and rescan sources first. No permanent extraction. Up to 64 MiB per member and 256 MiB per archive per pass; repeat analysis to resume larger archives.</p><button disabled={busy} onClick={()=>void run()}>Analyze archives</button> <button disabled={!busy} onClick={cancel}>Cancel analysis</button> <button disabled={busy} onClick={()=>void refresh().catch(e=>setMessage(String(e)))}>Refresh matches</button>{progress&&<div className="source"><div><strong>{progress.current_member}</strong><small>{progress.member_complete?'Member verified':`${progress.completed_members} members completed before this one`}</small><progress aria-label={`${progress.member_complete?'Verified':'Hashing'} archive member ${progress.current_member}`} max={Math.max(progress.member_size,1)} value={Math.min(progress.member_bytes,Math.max(progress.member_size,1))}/><small>{progress.member_bytes.toLocaleString()} / {progress.member_size.toLocaleString()} bytes</small></div></div>}<p role="status" aria-live="polite">{message}</p><p>{rows.length} matching pairs (maximum 1,000)</p>{rows.map((r,i)=><div className="source" key={i}><div><strong>{r.member}</strong><small>{r.archive_path}</small><p>Matches: {r.other_path}{r.other_member?' / '+r.other_member:''}</p><small>{r.size_bytes.toLocaleString()} identical bytes</small></div></div>)}</section>
}
