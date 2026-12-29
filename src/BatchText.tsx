import {useState} from 'react';
import {invoke} from '@tauri-apps/api/core';

type BatchTextFeedback = {kind:'success'|'error';text:string};

export function BatchText({ids,onChange}:{ids:number[];onChange:()=>void}){
 const [description,setDescription]=useState('');
 const [notes,setNotes]=useState('');
 const [append,setAppend]=useState(true);
 const [busy,setBusy]=useState(false);
 const [feedback,setFeedback]=useState<BatchTextFeedback|null>(null);
 const canApply=ids.length>0&&(description.length>0||notes.length>0);
 const updateDescription=(value:string)=>{setDescription(value);setFeedback(null)};
 const updateNotes=(value:string)=>{setNotes(value);setFeedback(null)};
 const apply=async()=>{
  if(busy||!canApply)return;
  if(!window.confirm('Apply text to selected models?'))return;
  setBusy(true);
  setFeedback(null);
  try{
   await invoke('batch_text',{ids,description:description||null,notes:notes||null,append});
   setFeedback({kind:'success',text:'Updated details for '+ids.length+' selected model(s).'});
   onChange();
  }catch(error){
   setFeedback({kind:'error',text:String(error)});
  }finally{
   setBusy(false);
  }
 };
 return <section aria-label="Batch text editor">
  <label>Batch description (blank = unchanged)<input aria-label="Batch description" value={description} onChange={e=>updateDescription(e.target.value)}/></label>
  <label>Batch notes (blank = unchanged)<input aria-label="Batch notes" value={notes} onChange={e=>updateNotes(e.target.value)}/></label>
  <label><input type="checkbox" checked={append} onChange={e=>{setAppend(e.target.checked);setFeedback(null)}}/> Append rather than replace</label>
  <button disabled={busy||!canApply} onClick={()=>void apply()}>{busy?'Applying…':'Apply batch text'}</button>
  {feedback&&<p role={feedback.kind==='error'?'alert':'status'}>{feedback.text}</p>}
 </section>
}
