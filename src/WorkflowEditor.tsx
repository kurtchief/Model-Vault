import {useMemo} from 'react';

export type MeshStep={id:string;operation:'analyze_stl'|'transform_stl';input:string;scale:number;translation:[number,number,number]};
const idPattern=/^[a-z][a-z0-9_]{0,31}$/;

export function parseWorkflowSteps(json:string):MeshStep[]{
 const raw:unknown=JSON.parse(json);
 if(!Array.isArray(raw)||raw.length<1||raw.length>16)throw Error('Use 1 to 16 steps');
 const meshes=new Set(['$source']), ids=new Set<string>();
 return raw.map((item:unknown)=>{
  if(!item||typeof item!=='object'||Array.isArray(item))throw Error('Invalid step');
  const s=item as Record<string,unknown>;
  if(Object.keys(s).some(k=>!['id','operation','input','scale','translation'].includes(k)))throw Error('Unknown step field');
  const {id,operation}=s, input=s.input??'$source', scale=s.scale??1, translation=s.translation??[0,0,0];
  if(typeof id!=='string'||!idPattern.test(id)||ids.has(id)||
   (operation!=='analyze_stl'&&operation!=='transform_stl')||typeof input!=='string'||!meshes.has(input))throw Error('Invalid step or mesh connection');
  if(typeof scale!=='number'||!Number.isFinite(scale)||scale<=0||scale>1_000_000||!Array.isArray(translation)||translation.length!==3||
   translation.some(v=>typeof v!=='number'||!Number.isFinite(v)||Math.abs(v)>1_000_000)||
   (operation==='analyze_stl'&&(scale!==1||translation.some(v=>v!==0))))throw Error('Invalid transform parameters');
  ids.add(id);if(operation==='transform_stl')meshes.add(id);
  return {id,operation,input,scale,translation:translation as [number,number,number]};
 });
}

export function removeWorkflowStep(steps:MeshStep[],id:string):MeshStep[]{
 const removed=steps.find(s=>s.id===id);
 if(!removed||steps.length===1)return steps;
 return steps.filter(s=>s.id!==id).map(s=>s.input===id?{...s,input:removed.input}:s);
}

export function addWorkflowStep(steps:MeshStep[],operation:MeshStep['operation']):MeshStep[]{
 if(steps.length>=16)return steps;
 let n=1;while(steps.some(s=>s.id==='step_'+n))n++;
 const input=[...steps].reverse().find(s=>s.operation==='transform_stl')?.id??'$source';
 return [...steps,{id:'step_'+n,operation,input,scale:1,translation:[0,0,0]}];
}

export function WorkflowEditor({value,onChange}:{value:string;onChange:(value:string)=>void}){
 const parsed=useMemo(()=>{try{return {steps:parseWorkflowSteps(value),error:''}}catch(e){return {steps:[] as MeshStep[],error:String(e)}}},[value]);
 const steps=parsed.steps;
 function publish(next:MeshStep[]){onChange(JSON.stringify(next,null,2))}
 function update(index:number,patch:Partial<MeshStep>){
  let next=steps.map((s,i)=>i===index?{...s,...patch}:s);
  if(patch.operation==='analyze_stl'){
   const old=steps[index];
   next=next.map((s,i)=>i>index&&s.input===old.id?{...s,input:old.input}:s);
   next[index]={...next[index],scale:1,translation:[0,0,0]};
  }
  publish(next);
 }
 if(parsed.error)return <p role="alert">{parsed.error}. Switch to JSON to correct the workflow.</p>;
 return <section aria-label="Visual workflow editor">
  <p>Each node receives the source mesh or an earlier transform output. Connections can branch.</p>
  {steps.map((s,i)=><article className="panel" key={s.id}>
   <strong>{i+1}. {s.id}</strong>
   <label>Operation<select value={s.operation} onChange={e=>update(i,{operation:e.target.value as MeshStep['operation']})}>
    <option value="transform_stl">Transform mesh</option><option value="analyze_stl">Analyze mesh</option>
   </select></label>
   <label>Mesh input<select value={s.input} onChange={e=>update(i,{input:e.target.value})}>
    <option value="$source">Source mesh</option>{steps.slice(0,i).filter(p=>p.operation==='transform_stl').map(p=><option key={p.id} value={p.id}>{p.id}</option>)}
   </select></label>
   {s.operation==='transform_stl'&&<><label>Scale<input type="number" min="0.000001" max="1000000" step="any" value={s.scale}
    onChange={e=>update(i,{scale:Math.min(1_000_000,Math.max(0.000001,Number(e.target.value)))})}/></label>
    {(['X','Y','Z'] as const).map((axis,j)=><label key={axis}>Translation {axis}<input type="number" min="-1000000" max="1000000" step="any" value={s.translation[j]}
     onChange={e=>{const translation=[...s.translation] as MeshStep['translation'];translation[j]=Math.min(1_000_000,Math.max(-1_000_000,Number(e.target.value)));update(i,{translation})}}/></label>)}
   </>}
   <button className="secondary" disabled={steps.length===1} onClick={()=>publish(removeWorkflowStep(steps,s.id))}>Remove node</button>
  </article>)}
  <div className="view-angles">{(['transform_stl','analyze_stl'] as const).map(op=><button key={op} disabled={steps.length>=16}
   onClick={()=>publish(addWorkflowStep(steps,op))}>Add {op==='transform_stl'?'transform':'analysis'}</button>)}</div>
 </section>;
}
