import {invoke} from '@tauri-apps/api/core';
import {useEffect,useRef,useState} from 'react';
import {formats,loadModel,packageMetadata,parseModel} from './Formats';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
export type PreviewModel={id:number;name:string;format:string;available:boolean;size_bytes:number|null;modified_at:string|null;archiveIndex?:number};
export function supported(m:PreviewModel){return m.available&&formats.includes(m.format)&& (m.size_bytes??0)<=64*1024*1024}
async function geometry(m:PreviewModel & {archiveIndex?:number}){if(m.archiveIndex!==undefined)return parseModel(await invoke<ArrayBuffer>('archive_stl_bytes',{id:m.id,index:m.archiveIndex}),m.format);return loadModel(m.id,m.format)}
function dispose(obj:THREE.Object3D){obj.traverse(o=>{if(o instanceof THREE.Mesh||o instanceof THREE.Line||o instanceof THREE.Points){o.geometry.dispose();for(const m of Array.isArray(o.material)?o.material:[o.material]){for(const v of Object.values(m))if(v instanceof THREE.Texture)v.dispose();m.dispose()}}})}
function sceneFor(obj:THREE.Object3D,w:number,h:number,format:string){
 const scene=new THREE.Scene();scene.background=new THREE.Color(0x202633);
 const box=new THREE.Box3().setFromObject(obj);const size=box.getSize(new THREE.Vector3());const center=box.getCenter(new THREE.Vector3());
 const extent=Math.max(size.x,size.y,size.z);
 if(!Number.isFinite(extent)||extent<=0||!center.toArray().every(Number.isFinite))throw new Error('Invalid or empty geometry');
 obj.position.sub(center);const pivot=new THREE.Group();pivot.add(obj);if(['stl','3mf','amf','step','stp','iges','igs'].includes(format))pivot.rotation.x=-Math.PI/2;scene.add(pivot);scene.add(new THREE.HemisphereLight(0xffffff,0x49556b,2));
 const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(2,4,3);scene.add(light);
 const camera=new THREE.PerspectiveCamera(40,w/h,extent/1000,extent*100);const distance=size.length()/2/Math.sin(Math.min(THREE.MathUtils.degToRad(20),Math.atan(Math.tan(THREE.MathUtils.degToRad(20))*w/h)));camera.position.set(1,.65,1).normalize().multiplyScalar(distance*1.08);camera.lookAt(0,0,0);
 let triangles=0;obj.traverse(o=>{if(o instanceof THREE.Mesh){const g=o.geometry;triangles+=(g.index?.count??g.attributes.position?.count??0)/3}});
 return {scene,camera,size,triangles:Math.floor(triangles)};
}
const cache=new Map<string,string>();let queue=Promise.resolve();
function thumbnail(m:PreviewModel,live:()=>boolean){const key=JSON.stringify(['v2',m.id,m.format,m.modified_at,m.size_bytes,m.archiveIndex]);const work=queue.then(async()=>{
 if(!live())throw Error('Thumbnail cancelled');
 if(cache.has(key))return cache.get(key)!;
 const stored=await invoke<string|null>('cached_thumbnail',{id:m.id,key}).catch(()=>null);if(stored)return stored;if(!live())throw Error('Thumbnail cancelled');
 const obj=await geometry(m);let renderer:THREE.WebGLRenderer|undefined;
 try{const {scene,camera}=sceneFor(obj,192,144,m.format);renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(192,144);renderer.render(scene,camera);const url=renderer.domElement.toDataURL('image/png');void invoke('cache_thumbnail',{id:m.id,key,data:url}).catch(()=>{});cache.set(key,url);if(cache.size>128)cache.delete(cache.keys().next().value!);return url}
 finally{dispose(obj);renderer?.dispose();renderer?.forceContextLoss()}
 });queue=work.then(()=>{},()=>{});return work}
export function Thumbnail({model}:{model:PreviewModel}){
 const host=useRef<HTMLDivElement>(null);const [url,setUrl]=useState('');const [failed,setFailed]=useState(false);
 useEffect(()=>{let live=true;setUrl('');setFailed(false);if(!supported(model)||!host.current)return;
 const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){observer.disconnect();void thumbnail(model,()=>live).then(v=>{if(live)setUrl(v)}).catch(()=>{if(live)setFailed(true)})} });observer.observe(host.current);return()=>{live=false;observer.disconnect()}},[model.id,model.modified_at,model.size_bytes,model.available,model.format,model.archiveIndex]);
 return <div ref={host} className="thumbnail">{url?<img src={url} alt="Model thumbnail"/>:<span>{failed?'Preview unavailable':model.format.toUpperCase()}</span>}</div>
}
export function Viewer({model,onClose}:{model:PreviewModel;onClose:()=>void}){
 const host=useRef<HTMLDivElement>(null);const [info,setInfo]=useState('Loading model…');const [metadata,setMetadata]=useState('');useEffect(()=>{let live=true;setMetadata('');if(model.format==='3mf'&&model.archiveIndex===undefined)void packageMetadata(model.id).then(v=>{if(live)setMetadata(v)}).catch(e=>{if(live)setMetadata(String(e))});return()=>{live=false}},[model.id,model.format,model.archiveIndex]);const reset=useRef<()=>void>(()=>{});const angle=useRef<(v:string)=>void>(()=>{});const [expanded,setExpanded]=useState(false);const [grid,setGrid]=useState(false);const [auto,setAuto]=useState(false);const autoRef=useRef(false);useEffect(()=>{autoRef.current=auto},[auto]);const gridRef=useRef<THREE.GridHelper|null>(null);useEffect(()=>{if(gridRef.current)gridRef.current.visible=grid},[grid]);
 useEffect(()=>{let live=true;let obj:THREE.Object3D|undefined;let renderer:THREE.WebGLRenderer|undefined;let controls:OrbitControls|undefined;let resize:ResizeObserver|undefined;let frame=0;
 void (async()=>{try{const loaded=await geometry(model);if(!live){dispose(loaded);return}obj=loaded;const el=host.current!;const w=Math.max(el.clientWidth,1),h=Math.max(el.clientHeight,1);const {scene,camera,size,triangles}=sceneFor(obj,w,h,model.format);
 const helper=new THREE.GridHelper(size.length()*1.5,20);helper.position.y=-new THREE.Box3().setFromObject(scene.children[0]).getSize(new THREE.Vector3()).y/2;helper.visible=false;scene.add(helper);gridRef.current=helper;setGrid(false);renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));renderer.setSize(w,h);el.appendChild(renderer.domElement);controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.minPolarAngle=.01;controls.maxPolarAngle=Math.PI-.01;controls.saveState();reset.current=()=>controls?.reset();const distance=camera.position.length();angle.current=(v)=>{if(!controls)return;const directions:Record<string,number[]>={Isometric:[1,.65,1],Front:[0,0,1],Back:[0,0,-1],Left:[-1,0,0],Right:[1,0,0],Top:[0,1,.001],Bottom:[0,-1,.001]};const d=directions[v];if(!d)return;controls.reset();controls.target.set(0,0,0);camera.position.set(d[0],d[1],d[2]).normalize().multiplyScalar(distance);controls.update()};
 resize=new ResizeObserver(()=>{if(!renderer)return;const w=Math.max(el.clientWidth,1),h=Math.max(el.clientHeight,1);camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h)});resize.observe(el);
 setInfo(size.toArray().map(v=>v.toFixed(2)).join(' × ')+( ['step','stp','iges','igs'].includes(model.format)?' mm · ':' model units · ')+triangles.toLocaleString()+' triangles');
 const tick=()=>{if(!live)return;if(!document.hidden){if(controls){controls.autoRotate=autoRef.current;controls.update()}renderer?.render(scene,camera)}frame=requestAnimationFrame(tick)};tick();
 }catch(e){if(live)setInfo(String(e))}})();
 return()=>{live=false;cancelAnimationFrame(frame);resize?.disconnect();controls?.dispose();if(obj)dispose(obj);renderer?.domElement.remove();renderer?.dispose();renderer?.forceContextLoss();gridRef.current?.geometry.dispose();gridRef.current?.material.dispose();gridRef.current=null;reset.current=()=>{};angle.current=()=>{}}
 },[model.id,model.modified_at,model.size_bytes,model.archiveIndex]);
 return <section className={"panel viewer-panel "+(expanded?"viewer-expanded":"")}><div className="panel-head"><h2>{model.name}</h2><button onClick={()=>setExpanded(v=>!v)}>{expanded?"Exit fullscreen":"Fullscreen"}</button><button className="secondary" onClick={onClose}>Close preview</button></div><div className="view-angles"><button onClick={()=>setGrid(v=>!v)}>{grid?"Hide grid":"Show grid"}</button><button onClick={()=>setAuto(v=>!v)}>{auto?"Stop rotation":"Auto rotate"}</button>{["Isometric","Front","Back","Left","Right","Top","Bottom"].map(v=><button key={v} onClick={()=>angle.current(v)}>{v}</button>)}</div><div ref={host} className="viewer" onDoubleClick={()=>reset.current()}/><p>{info}</p>{metadata&&<p>{metadata}</p>}<button className="secondary" onClick={()=>reset.current()}>Reset camera</button><p>Drag to rotate, scroll to zoom, right drag to pan. Units are not assumed to be millimeters.</p></section>
}
