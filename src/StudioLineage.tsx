import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';

type Relationship={relationship:'source'|'derived';id:number;name:string;operation:string;parameters:string;sha256:string};

export function StudioLineage({id}:{id:number}){
 const [links,setLinks]=useState<Relationship[]>([]);
 const [error,setError]=useState('');
 useEffect(()=>{let live=true;setLinks([]);setError('');
  void invoke<Relationship[]>('studio_lineage',{id}).then(v=>{if(live)setLinks(v)}).catch(e=>{if(live)setError(String(e))});
  return()=>{live=false};
 },[id]);
 if(error)return <p role="alert">Studio relationships unavailable. {error}</p>;
 if(!links.length)return null;
 return <details><summary>Studio relationships</summary>{links.map(link=><p key={link.relationship+link.id}>
  {link.relationship==='source'?'Source':'Derived'} · {link.name} · {link.operation}
  <br/><small>SHA-256 {link.sha256} · Settings {link.parameters}</small>
 </p>)}</details>;
}
