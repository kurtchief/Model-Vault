import {invoke} from '@tauri-apps/api/core';
import {thumbnailKey} from './ThumbnailCacheKey';
export {thumbnailKey} from './ThumbnailCacheKey';
import {thumbnailDescription} from './ThumbnailDescription';
import {shouldRenderFilesystemWithSidecars,shouldReuseCachedThumbnail,shouldUseThumbnailWorker} from './ThumbnailRenderPolicy';
import {useEffect,useRef,useState} from 'react';
import {formats,loadModel,loadModelWithContentSha256,packageMetadata,parseModel} from './Formats';
import {sceneFor} from './ThumbnailScene';
import {backgroundThumbnailSupported,workerGeometry,workerRender} from './ThumbnailGeometry';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
export type PreviewModel={id:number;name:string;format:string;available:boolean;size_bytes:number|null;modified_at:string|null;location_id?:number;thumbnail_revision?:number;archive_source_hash?:string|null;archiveIndex?:number;archiveSourceHash?:string|null};
export function supported(m:PreviewModel){return m.available&&formats.includes(m.format)&& (m.size_bytes??0)<=64*1024*1024}
async function geometry(m:PreviewModel & {archiveIndex?:number}){if(m.archiveIndex!==undefined){const archive={id:m.id,index:m.archiveIndex,sourceSha256:m.archiveSourceHash??null};return parseModel(await invoke<ArrayBuffer>('archive_stl_bytes',{id:m.id,index:m.archiveIndex,sourceSha256:m.archiveSourceHash??null}),m.format,m.id,archive)}if(!m.location_id)throw Error('The selected model location is unavailable');return loadModel(m.id,m.format,m.location_id)}
function dispose(obj:THREE.Object3D){obj.traverse(o=>{if(o instanceof THREE.Mesh||o instanceof THREE.Line||o instanceof THREE.Points){o.geometry.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material]){for(const v of Object.values(m))if(v instanceof THREE.Texture)v.dispose();m.dispose()}}})}
const cache=new Map<string,string>();let sharedRenderer:THREE.WebGLRenderer|undefined;
type Task={key:string;model:PreviewModel;clients:{live:()=>boolean;visible:()=>boolean;resolve:(s:string)=>void;reject:(e:unknown)=>void}[]};
const pending=new Map<string,Task>();let current:Task|undefined;let running=false;let paused=false;let active=0;let idleSince=Date.now();const listeners=new Set<()=>void>();
function thumbnailWorkerFormats(model:PreviewModel,visible:boolean){return backgroundThumbnailSupported(model.format)&&shouldUseThumbnailWorker(model.format,model.archiveIndex,visible)}
function notify(){if(pending.size+active>0)idleSince=Date.now();for(const fn of listeners)fn()}
function schedule(){if(running||paused)return;running=true;setTimeout(()=>void drain(),16)}
async function drain(){
 try {
  while(!paused&&pending.size){
   const tasks=[...pending.values()];
   const t=tasks.find(t=>t.clients.some(c=>c.live()&&c.visible()))??tasks[0];
   pending.delete(t.key);
   if(!t.clients.some(c=>c.live())){t.clients.forEach(c=>c.reject(Error('Thumbnail cancelled')));continue}
   active=1;current=t;notify();
   try {
    const visible=t.clients.some(c=>c.live()&&c.visible());
    const reuseCache=shouldReuseCachedThumbnail(t.model.format,t.model.archiveIndex,visible);
    const companionAware=shouldRenderFilesystemWithSidecars(t.model.format,t.model.archiveIndex,visible);
    let cacheKey=t.key;
    let url=reuseCache?cache.get(cacheKey)??await invoke<string|null>('cached_thumbnail',{id:t.model.id,key:cacheKey}).catch(()=>null):null;
    if(!url){
     if(!t.clients.some(c=>c.live()&&c.visible())&&!thumbnailWorkerFormats(t.model,false))throw Error('Deferred: format requires interactive rendering');
     await new Promise(r=>setTimeout(r,16));
     if(!t.clients.some(c=>c.live()))throw Error('Thumbnail cancelled');
     const useWorker=thumbnailWorkerFormats(t.model,visible)&&!companionAware;
     if(useWorker)url=(await workerRender(t.model))??null;
     let obj:THREE.Object3D|undefined;
     if(!url&&companionAware){
      if(!t.model.location_id||t.model.thumbnail_revision===undefined)throw Error('A revisioned model location is required for sidecar thumbnails');
      const loaded=await loadModelWithContentSha256(t.model.id,t.model.format,t.model.location_id);
      obj=loaded.object;
      cacheKey=thumbnailKey({...t.model,contentSha256:loaded.contentSha256});
      url=cache.get(cacheKey)??await invoke<string|null>('cached_thumbnail',{id:t.model.id,key:cacheKey}).catch(()=>null);
      if(url){dispose(obj);obj=undefined}
     }
     if(!url){
      if(!t.clients.some(c=>c.live()&&c.visible())){if(obj)dispose(obj);throw Error('Deferred: background rendering requires worker support')}
      obj??=await (useWorker?workerGeometry(t.model):geometry(t.model));
      try{
       const {scene,camera}=sceneFor(obj,192,144,t.model.format);
       const renderer=sharedRenderer??(sharedRenderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true}));
       renderer.setSize(192,144);renderer.render(scene,camera);
       url=renderer.domElement.toDataURL('image/webp',0.88);
      }finally{dispose(obj);obj=undefined}
     }
     if(!url)throw Error('Thumbnail rendering produced no image');
     await invoke('cache_thumbnail',{id:t.model.id,key:cacheKey,data:url});
    }
    cache.set(cacheKey,url);
    if(cache.size>128)cache.delete(cache.keys().next().value!);
    t.clients.forEach(c=>c.resolve(url!));
   }catch(e){t.clients.forEach(c=>c.reject(e))}
   finally{active=0;current=undefined;notify()}
   await new Promise(r=>setTimeout(r,16));
  }
 }finally{running=false;notify();if(!paused&&pending.size)schedule()}
}
export function thumbnail(m:PreviewModel,live:()=>boolean,visible:()=>boolean){
 const key=thumbnailKey(m);
 if(shouldReuseCachedThumbnail(m.format,m.archiveIndex,visible())&&cache.has(key))return Promise.resolve(cache.get(key)!);
 return new Promise<string>((resolve,reject)=>{
  let t=current?.key===key?current:pending.get(key);
  if(!t){t={key,model:m,clients:[]};pending.set(key,t)}
  t.clients.push({live,visible,resolve,reject});notify();schedule();
 });
}
export function ThumbnailProgress(){const [,update]=useState(0);const [count,setCount]=useState(pending.size+active);useEffect(()=>{const timer=setInterval(()=>{const n=pending.size+active;if(n||Date.now()-idleSince>2500)setCount(n);update(v=>v+1)},500);return()=>clearInterval(timer)},[]);return <div className="thumbnail-status" role="status"><span>{count?'Generating thumbnails':'Thumbnail queue idle'}{paused?' · Paused':''}</span><button onClick={()=>{paused=!paused;notify();schedule()}}>{paused?'Resume':'Pause'}</button></div>}
export function Thumbnail({model}:{model:PreviewModel}){
 const host=useRef<HTMLDivElement>(null);const [url,setUrl]=useState('');const [failed,setFailed]=useState('');
 useEffect(()=>{let live=true;let visible=false;let requested=false;setUrl('');setFailed('');if(!supported(model)||!host.current)return;const observer=new IntersectionObserver(entries=>{visible=entries.some(e=>e.isIntersecting);if(visible&&!requested){requested=true;void thumbnail(model,()=>live,()=>visible).then(v=>{if(live)setUrl(v)}).catch(e=>{if(live)setFailed(String(e))})}});observer.observe(host.current);return()=>{live=false;observer.disconnect()}},[model.id,model.modified_at,model.size_bytes,model.available,model.format,model.location_id,model.thumbnail_revision,model.archiveIndex,model.archiveSourceHash]);
 const description=thumbnailDescription(model.format,model.archiveIndex!==undefined,model.format.toLowerCase()==='obj'&&model.archiveIndex===undefined);
 return <div ref={host} className="thumbnail" title={failed||description}>{url?<img src={url} alt={description}/>:<span>{failed?'Preview unavailable':model.format.toUpperCase()}</span>}</div>
}
export function Viewer({model,onClose,onPrint}:{model:PreviewModel;onClose:()=>void;onPrint?:()=>void}){
 const host=useRef<HTMLDivElement>(null);const [info,setInfo]=useState('Loading model…');const [metadata,setMetadata]=useState('');useEffect(()=>{let live=true;setMetadata('');if(model.format==='3mf'&&model.archiveIndex===undefined&&model.location_id)void packageMetadata(model.id,model.location_id).then(v=>{if(live)setMetadata(v)}).catch(e=>{if(live)setMetadata(String(e))});return()=>{live=false}},[model.id,model.location_id,model.format,model.archiveIndex,model.archiveSourceHash]);const reset=useRef<()=>void>(()=>{});const angle=useRef<(v:string)=>void>(()=>{});const [expanded,setExpanded]=useState(false);const [grid,setGrid]=useState(false);const [auto,setAuto]=useState(false);const [orthographic,setOrthographic]=useState(false);const [wireframe,setWireframe]=useState(false);const [color,setColor]=useState('');const appearance=useRef({wireframe,color});useEffect(()=>{appearance.current={wireframe,color}},[wireframe,color]);const autoRef=useRef(false);useEffect(()=>{autoRef.current=auto},[auto]);const gridRef=useRef<THREE.GridHelper|null>(null);useEffect(()=>{if(gridRef.current)gridRef.current.visible=grid},[grid]);
 useEffect(()=>{let live=true;let obj:THREE.Object3D|undefined;let renderer:THREE.WebGLRenderer|undefined;let controls:OrbitControls|undefined;let resize:ResizeObserver|undefined;let frame=0;
 void (async()=>{try{const loaded=await geometry(model);if(!live){dispose(loaded);return}obj=loaded;const el=host.current!;const w=Math.max(el.clientWidth,1),h=Math.max(el.clientHeight,1);const {scene,camera:perspective,size,triangles}=sceneFor(obj,w,h,model.format);const half=perspective.position.length()*Math.tan(THREE.MathUtils.degToRad(20));const camera=orthographic?new THREE.OrthographicCamera(-half*w/h,half*w/h,half,-half,perspective.near,perspective.far):perspective;camera.position.copy(perspective.position);camera.lookAt(0,0,0);const materials=new Map<THREE.MeshStandardMaterial|THREE.MeshPhongMaterial|THREE.MeshBasicMaterial,THREE.Color>();obj.traverse(o=>{if(o instanceof THREE.Mesh)for(const m of Array.isArray(o.material)?o.material:[o.material])if(m instanceof THREE.MeshStandardMaterial||m instanceof THREE.MeshPhongMaterial||m instanceof THREE.MeshBasicMaterial)materials.set(m,m.color.clone())});let lastAppearance:typeof appearance.current|undefined;
 const helper=new THREE.GridHelper(size.length()*1.5,20);helper.position.y=-new THREE.Box3().setFromObject(scene.children[0]).getSize(new THREE.Vector3()).y/2;helper.visible=false;scene.add(helper);gridRef.current=helper;setGrid(false);renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));renderer.setSize(w,h);el.appendChild(renderer.domElement);controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.minPolarAngle=.01;controls.maxPolarAngle=Math.PI-.01;controls.saveState();reset.current=()=>controls?.reset();const distance=camera.position.length();angle.current=(v)=>{if(!controls)return;const directions:Record<string,number[]>={Isometric:[1,.65,1],Front:[0,0,1],Back:[0,0,-1],Left:[-1,0,0],Right:[1,0,0],Top:[0,1,.001],Bottom:[0,-1,.001]};const d=directions[v];if(!d)return;controls.reset();controls.target.set(0,0,0);camera.position.set(d[0],d[1],d[2]).normalize().multiplyScalar(distance);controls.update()};
 resize=new ResizeObserver(()=>{if(!renderer)return;const w=Math.max(el.clientWidth,1),h=Math.max(el.clientHeight,1);if(camera instanceof THREE.PerspectiveCamera)camera.aspect=w/h;else{camera.left=-half*w/h;camera.right=half*w/h}camera.updateProjectionMatrix();renderer.setSize(w,h)});resize.observe(el);
 setInfo(size.toArray().map(v=>v.toFixed(2)).join(' × ')+( ['step','stp','iges','igs'].includes(model.format)?' mm · ':' model units · ')+triangles.toLocaleString()+' triangles');
 const tick=()=>{if(!live)return;if(!document.hidden){if(lastAppearance!==appearance.current){lastAppearance=appearance.current;for(const [m,original] of materials){m.wireframe=lastAppearance.wireframe;m.color.copy(original);if(lastAppearance.color)m.color.set(lastAppearance.color);m.needsUpdate=true}}if(controls){controls.autoRotate=autoRef.current;controls.update()}renderer?.render(scene,camera)}frame=requestAnimationFrame(tick)};tick();
 }catch(e){if(live)setInfo(String(e))}})();
 return()=>{live=false;cancelAnimationFrame(frame);resize?.disconnect();controls?.dispose();if(obj)dispose(obj);renderer?.domElement.remove();renderer?.dispose();renderer?.forceContextLoss();gridRef.current?.geometry.dispose();if(gridRef.current){for(const m of Array.isArray(gridRef.current.material)?gridRef.current.material:[gridRef.current.material])m.dispose()}gridRef.current=null;reset.current=()=>{};angle.current=()=>{}}
 },[model.id,model.location_id,model.modified_at,model.size_bytes,model.archiveIndex,model.archiveSourceHash,model.format,orthographic]);
 return <section className={"panel viewer-panel "+(expanded?"viewer-expanded":"")}><div className="panel-head"><h2>{model.name}</h2>{onPrint&&<button onClick={onPrint}>Print</button>}<button onClick={()=>setExpanded(v=>!v)}>{expanded?"Exit fullscreen":"Fullscreen"}</button><button className="secondary" onClick={onClose}>Close preview</button></div><div className="view-angles"><button onClick={()=>setGrid(v=>!v)}>{grid?"Hide grid":"Show grid"}</button><button onClick={()=>setAuto(v=>!v)}>{auto?"Stop rotation":"Auto rotate"}</button><button onClick={()=>setOrthographic(v=>!v)}>{orthographic?"Perspective":"Orthographic"}</button><button onClick={()=>setWireframe(v=>!v)}>{wireframe?"Solid":"Wireframe"}</button><label>Color <input type="color" value={color||"#7898d1"} onChange={e=>setColor(e.target.value)}/></label><button onClick={()=>setColor("")}>Original color</button></div><div className="viewer-wrap"><div ref={host} className="viewer" onDoubleClick={()=>reset.current()}/><div className="orientation-pad" aria-label="View orientation">{["Top","Left","Front","Right","Back","Bottom","Isometric"].map(v=><button key={v} onClick={()=>angle.current(v)}>{v}</button>)}</div></div><p>{info}</p>{metadata&&<p>{metadata}</p>}<button className="secondary" onClick={()=>reset.current()}>Reset camera</button><p>Drag to rotate, scroll to zoom, right drag to pan. Units are not assumed to be millimeters.</p></section>
}
