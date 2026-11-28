import {useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
import {STLLoader} from 'three/addons/loaders/STLLoader.js';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {Mesh,BufferGeometry} from 'three';
type Model={id:number;name:string;path:string;format:string;available:boolean;size_bytes:number|null};
type Page={total:number;models:Model[]};
export function triangleKey(vertices:number[][]):string{
 return vertices.map(v=>v.map(n=>{if(!Number.isFinite(n))throw Error('Invalid geometry');return Math.round(n*100000).toString()}).join(',')).sort().join('|')
}
async function fingerprint(m:Model){
 const raw=await invoke<ArrayBuffer>('model_bytes',{id:m.id});const keys:string[]=[];const triangles:number[][][]=[];
 const add=(g:BufferGeometry)=>{const p=g.getAttribute('position');const index=g.index;const count=index?.count??p.count;if(count%3!==0||triangles.length+count/3>250000)throw Error('Geometry limit exceeded');for(let i=0;i<count;i+=3){const vertices=[];for(let j=0;j<3;j++){const k=index?index.getX(i+j):i+j;vertices.push([p.getX(k),p.getY(k),p.getZ(k)])}triangles.push(vertices)}};
 if(m.format==='stl'){const g=new STLLoader().parse(raw);try{add(g)}finally{g.dispose()}}else{const o=new OBJLoader().parse(new TextDecoder().decode(raw));try{o.traverse(n=>{if(n instanceof Mesh)add(n.geometry)})}finally{o.traverse(n=>{if(n instanceof Mesh){n.geometry.dispose();for(const mat of Array.isArray(n.material)?n.material:[n.material])mat.dispose()}})}}
 if(!triangles.length)throw Error('Empty geometry');const min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];for(const t of triangles)for(const v of t)for(let k=0;k<3;k++){min[k]=Math.min(min[k],v[k]);max[k]=Math.max(max[k],v[k])}const extent=Math.max(...max.map((v,k)=>v-min[k]));if(!Number.isFinite(extent)||extent<=0)throw Error('Invalid extent');for(const t of triangles)keys.push(triangleKey(t.map(v=>v.map((n,k)=>(n-min[k])/extent))));const bytes=new TextEncoder().encode(keys.sort().join('\n'));const digest=await crypto.subtle.digest('SHA-256',bytes);return Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('')
}
export function GeometryDuplicates(){
 const [busy,setBusy]=useState(false);const [groups,setGroups]=useState<Model[][]>([]);const [status,setStatus]=useState('');
 const run=async()=>{setBusy(true);setGroups([]);let errors=0,processed=0;const map=new Map<string,Model[]>();try{for(let offset=0;;offset+=100){const page=await invoke<Page>('library_page',{offset});for(const m of page.models){if(!m.available||!['stl','obj'].includes(m.format))continue;try{const key=await fingerprint(m);map.set(key,[...(map.get(key)??[]),m]);processed++}catch{errors++}setStatus(processed+' processed, '+errors+' skipped');await new Promise(r=>setTimeout(r,0))}if(offset+100>=page.total)break}setGroups([...map.values()].filter(g=>g.length>1))}catch(e){setStatus(String(e))}finally{setBusy(false)}};
 return <section className="panel"><h2>Geometry candidates</h2><p>STL/OBJ triangle comparison ignores triangle order and winding; coordinates normalized for translation and uniform scale, then rounded to five decimals. Rotation and different tessellation are not matched. Candidates require manual review.</p><button disabled={busy} onClick={()=>void run()}>{busy?'Comparing…':'Compare geometry'}</button><p>{status}</p>{groups.map((g,i)=><div key={i}><h3>{g.length} matching meshes</h3>{g.map(m=><p key={m.id}>{m.path}</p>)}</div>)}</section>
}
