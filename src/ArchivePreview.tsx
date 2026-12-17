import {useEffect,useRef,useState} from 'react';import {invoke} from '@tauri-apps/api/core';import {Thumbnail,type PreviewModel} from './Preview';
import {archiveMemberPreviewModel,archiveThumbnailPreviewFormat} from './ArchivePreviewModel';
export type Entry={index:number;name:string;size:number;safe:boolean;model:boolean;source_sha256:string|null};
export function previewMembers(entries:Entry[]){return entries.filter(e=>e.model&&e.safe&&e.size<=64*1024*1024&&archiveThumbnailPreviewFormat(e.name.split('.').pop()??'')).slice(0,4)}
export function ArchiveThumbnail({model}:{model:PreviewModel}){
 const host=useRef<HTMLDivElement>(null);
 const indexedArchive=useRef<string|null>(null);
 const [entries,setEntries]=useState<Entry[]>([]);
 const [status,setStatus]=useState('Archive');
 useEffect(()=>{
  let live=true;
  let requestId:string|undefined;
  if(model.available&&model.archive_source_hash&&indexedArchive.current===JSON.stringify([model.id,model.archive_source_hash]))return;
  setEntries([]);
  indexedArchive.current=null;
  setStatus('Archive');
  if(!host.current||!['zip','7z','rar'].includes(model.format)||!model.available){
   if(!model.available)indexedArchive.current=null;
   return;
  }
  requestId=window.crypto.randomUUID();
  void invoke<Entry[]>('cached_archive_members',{id:model.id,requestId}).then(v=>{
   if(live){
    setEntries(v.filter(e=>e.model));
    const sourceHash=v.find(e=>e.source_sha256)?.source_sha256??model.archive_source_hash??null;
    indexedArchive.current=sourceHash?JSON.stringify([model.id,sourceHash]):null;
    setStatus(v.some(e=>e.model)?'No previewable model':'No 3D models');
   }
  }).catch(()=>{if(live)setStatus('Archive preview unavailable')});
  return()=>{
   live=false;
   if(requestId)void invoke<boolean>('cancel_archive_index',{requestId}).catch(()=>{});
  };
 },[model.id,model.modified_at,model.size_bytes,model.format,model.available,model.archive_source_hash]);
 const stls=previewMembers(entries);
 return <div ref={host} className={'archive-preview '+(stls.length<=1?'single':stls.length===3?'three':'')}>
  {stls.length?stls.map(e=><Thumbnail key={e.index} model={{...model,...archiveMemberPreviewModel(model,e)}}/>):<div className="thumbnail">{status}</div>}
  {entries.length>0&&<span className="archive-count">{entries.length} {entries.length===1?'model':'models'}</span>}
 </div>;
}
