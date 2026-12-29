import {useMemo} from 'react';

type WorkflowCondition={step:string;metric:'triangles'|'degenerate_triangles';operator:'gt'|'lt'|'eq'|'gte'|'lte';value:number};
export const WORKFLOW_CONDITION_OPERATORS=[
 {value:'gt',label:'Greater than'},
 {value:'gte',label:'Greater than or equal to'},
 {value:'lt',label:'Less than'},
 {value:'lte',label:'Less than or equal to'},
 {value:'eq',label:'Equal to'},
] as const;
type BlenderOperation='decimate'|'smooth'|'transform'|'uv_unwrap'|'cleanup';
export type MeshStep={id:string;operation:'analyze_stl'|'transform_stl'|'simplify_stl'|'generate_lods'|'repair_stl'|'add_base'|'svg_extrude'|'quad_remesh'|'boolean_stl'|'blender_mesh';input:string;operand?:string;boolean_operation?:'union'|'difference'|'intersection';engine_operation?:BlenderOperation;engine_settings?:Record<string,number|number[]>;max_surface_deviation?:number;scale:number;translation:[number,number,number];target_triangles?:number;target_quads?:number;remesher?:'autoremesher'|'instant_meshes'|'blender';lod_targets?:number[];base_shape?:'rectangular'|'circular';base_margin?:number;base_thickness?:number;width_mm?:number;height_mm?:number;bridge_mm?:number;condition:WorkflowCondition|null};
const idPattern=/^[a-z][a-z0-9_]{0,31}$/;
const isMeshOutput=(operation:string)=>['transform_stl','simplify_stl','generate_lods','repair_stl','add_base','svg_extrude','quad_remesh','boolean_stl','blender_mesh'].includes(operation);

export function parseWorkflowSteps(json:string):MeshStep[]{
 const raw:unknown=JSON.parse(json);
 if(!Array.isArray(raw)||raw.length<1||raw.length>16)throw Error('Use 1 to 16 steps');
 if(raw.some((item,index)=>item&&typeof item==='object'&&!Array.isArray(item)&&(item as Record<string,unknown>).engine_operation==='uv_unwrap'&&index!==raw.length-1))throw Error('UV unwrap must be the final workflow step');
 const meshes=new Set(['$source']), ids=new Set<string>(), analyses=new Set<string>();
 return raw.map((item:unknown)=>{
  if(!item||typeof item!=='object'||Array.isArray(item))throw Error('Invalid step');
  const s=item as Record<string,unknown>;
  if(Object.keys(s).some(k=>!['id','operation','input','operand','boolean_operation','engine_operation','engine_settings','max_surface_deviation','scale','translation','target_triangles','target_quads','remesher','lod_targets','base_shape','base_margin','base_thickness','width_mm','height_mm','bridge_mm','condition'].includes(k)))throw Error('Unknown step field');
  const {id,operation}=s, input=s.input??'$source', scale=s.scale??1, translation=s.translation??[0,0,0];
  if(typeof id!=='string'||!idPattern.test(id)||ids.has(id)||
   (operation!=='analyze_stl'&&operation!=='transform_stl'&&operation!=='simplify_stl'&&operation!=='generate_lods'&&operation!=='repair_stl'&&operation!=='add_base'&&operation!=='svg_extrude'&&operation!=='quad_remesh'&&operation!=='boolean_stl'&&operation!=='blender_mesh')||typeof input!=='string'||!meshes.has(input))throw Error('Invalid step or mesh connection');
  if(typeof scale!=='number'||!Number.isFinite(scale)||scale<=0||scale>1_000_000||!Array.isArray(translation)||translation.length!==3||
   translation.some(v=>typeof v!=='number'||!Number.isFinite(v)||Math.abs(v)>1_000_000)||
   ((operation==='analyze_stl'||operation==='simplify_stl'||operation==='generate_lods'||operation==='repair_stl'||operation==='add_base'||operation==='svg_extrude'||operation==='quad_remesh'||operation==='boolean_stl'||operation==='blender_mesh')&&(scale!==1||translation.some(v=>v!==0))))throw Error('Invalid transform parameters');
  const targetTriangles=s.target_triangles;
  if((operation==='simplify_stl'&&(!Number.isInteger(targetTriangles)||Number(targetTriangles)<1||Number(targetTriangles)>49_999))||
   (operation!=='simplify_stl'&&targetTriangles!==undefined))throw Error('Invalid target triangle count');
  const maxDeviation=s.max_surface_deviation;
  if(maxDeviation!==undefined&&((operation!=='simplify_stl'&&operation!=='generate_lods'&&operation!=='quad_remesh'&&operation!=='blender_mesh')||typeof maxDeviation!=='number'||!Number.isFinite(maxDeviation)||maxDeviation<=0||maxDeviation>100000))throw Error('Sampled surface-deviation limit requires mesh simplification or an external mesh operation and must be positive');
  const targetQuads=s.target_quads,remesher=s.remesher??'autoremesher';
  if((operation==='quad_remesh'&&(!Number.isInteger(targetQuads)||Number(targetQuads)<4||Number(targetQuads)>25000||!['autoremesher','instant_meshes','blender'].includes(String(remesher))))||
   (operation!=='quad_remesh'&&(targetQuads!==undefined||s.remesher!==undefined)))throw Error('Quad-remesh settings are outside supported bounds');
  const operand=s.operand, booleanOperation=s.boolean_operation;
  if((operation==='boolean_stl'&&(typeof operand!=='string'||!meshes.has(operand)||operand===input||!['union','difference','intersection'].includes(String(booleanOperation))))||
   (operation!=='boolean_stl'&&(operand!==undefined||booleanOperation!==undefined)))throw Error('Boolean settings require two earlier mesh inputs and a supported operation');
  const blenderOperation=s.engine_operation, blenderSettings=s.engine_settings;
  if(operation==='blender_mesh'){
   if(!['decimate','smooth','transform','uv_unwrap','cleanup'].includes(String(blenderOperation))||!blenderSettings||typeof blenderSettings!=='object'||Array.isArray(blenderSettings))throw Error('Choose a supported Blender operation and settings');
   const settings=blenderSettings as Record<string,unknown>;
   const bounded=(key:string,min:number,max:number)=>typeof settings[key]==='number'&&Number.isFinite(settings[key])&&Number(settings[key])>=min&&Number(settings[key])<=max;
   const valid=blenderOperation==='decimate'?Object.keys(settings).length===1&&bounded('ratio',0.01,1):
    blenderOperation==='smooth'?Object.keys(settings).length===2&&bounded('factor',-1,1)&&Number.isInteger(settings.iterations)&&Number(settings.iterations)>=1&&Number(settings.iterations)<=10:
    blenderOperation==='cleanup'?Object.keys(settings).length===1&&bounded('merge_distance',0,50):
    blenderOperation==='uv_unwrap'?Object.keys(settings).length===1&&bounded('island_margin',0,0.5):
    Object.keys(settings).length===3&&['translation','rotation_radians','scale'].every(key=>Array.isArray(settings[key])&&(settings[key] as unknown[]).length===3&&(settings[key] as unknown[]).every(v=>typeof v==='number'&&Number.isFinite(v)&&Math.abs(v)<=1_000_000))&&(settings.scale as number[]).every(v=>v!==0);
   if(!valid)throw Error('Blender settings are outside supported bounds');
  }else if(blenderOperation!==undefined||blenderSettings!==undefined)throw Error('Blender settings require a blender_mesh step');
  const lodTargets=s.lod_targets;
  if((operation==='generate_lods'&&(!Array.isArray(lodTargets)||lodTargets.length<2||lodTargets.length>8||
    lodTargets.some(v=>!Number.isInteger(v)||Number(v)<1||Number(v)>49_999)||lodTargets.some((v,i)=>i>0&&Number(lodTargets[i-1])<=Number(v))))||
   (operation!=='generate_lods'&&lodTargets!==undefined))throw Error('LOD targets must be 2 to 8 strictly descending triangle counts');
  const baseShape=s.base_shape, baseMargin=s.base_margin, baseThickness=s.base_thickness;
  if((operation==='add_base'&&((baseShape!=='rectangular'&&baseShape!=='circular')||typeof baseMargin!=='number'||!Number.isFinite(baseMargin)||baseMargin<0||baseMargin>100||
    typeof baseThickness!=='number'||!Number.isFinite(baseThickness)||baseThickness<=0||baseThickness>50))||
   (operation!=='add_base'&&(baseShape!==undefined||baseMargin!==undefined||baseThickness!==undefined)))throw Error('Base parameters must specify a bounded shape, margin and thickness only for add_base');
  const width=s.width_mm,height=s.height_mm,bridge=s.bridge_mm;
  if((operation==='svg_extrude'&&(input!=='$source'||ids.size!==0||typeof width!=='number'||!Number.isFinite(width)||width<1||width>500||
    typeof height!=='number'||!Number.isFinite(height)||height<0.1||height>100||typeof bridge!=='number'||!Number.isFinite(bridge)||bridge<0||bridge>10||s.condition!=null))||
   (operation!=='svg_extrude'&&(width!==undefined||height!==undefined||bridge!==undefined)))throw Error('SVG extrusion must be the first step with bounded width, height and bridge');
  let condition:WorkflowCondition|null=null;
  if(s.condition!=null){
   if(typeof s.condition!=='object'||Array.isArray(s.condition))throw Error('Invalid condition');
   const c=s.condition as Record<string,unknown>;
   if(Object.keys(c).some(k=>!['step','metric','operator','value'].includes(k))||typeof c.step!=='string'||!analyses.has(c.step)||
    (c.metric!=='triangles'&&c.metric!=='degenerate_triangles')||
    (c.operator!=='gt'&&c.operator!=='lt'&&c.operator!=='eq'&&c.operator!=='gte'&&c.operator!=='lte')||
    typeof c.value!=='number'||!Number.isInteger(c.value)||c.value<0||c.value>2_000_000)throw Error('Invalid analysis condition');
   condition={step:c.step,metric:c.metric,operator:c.operator,value:c.value};
  }
  ids.add(id);if(operation==='transform_stl'||operation==='simplify_stl'||operation==='generate_lods'||operation==='repair_stl'||operation==='add_base'||operation==='svg_extrude'||operation==='quad_remesh'||operation==='boolean_stl'||operation==='blender_mesh')meshes.add(id);else analyses.add(id);
  return {id,operation,input,scale,translation:translation as [number,number,number],...(maxDeviation!==undefined?{max_surface_deviation:Number(maxDeviation)}:{}),...(operation==='simplify_stl'?{target_triangles:Number(targetTriangles)}:{}),...(operation==='quad_remesh'?{target_quads:Number(targetQuads),remesher:remesher as MeshStep['remesher']}:{}) ,...(operation==='blender_mesh'?{engine_operation:blenderOperation as BlenderOperation,engine_settings:blenderSettings as Record<string,number|number[]>}:{}),...(operation==='boolean_stl'?{operand:operand as string,boolean_operation:booleanOperation as MeshStep['boolean_operation']}:{}) ,...(operation==='generate_lods'?{lod_targets:lodTargets as number[]}:{}),...(operation==='add_base'?{base_shape:baseShape as 'rectangular'|'circular',base_margin:baseMargin as number,base_thickness:baseThickness as number}:{}),...(operation==='svg_extrude'?{width_mm:Number(width),height_mm:Number(height),bridge_mm:Number(bridge)}:{}),condition};
 });
}

export function parseRecipeDocument(json:string):{schema_version:1;name:string;steps:MeshStep[]}{
 if(json.length>32768)throw Error('Recipe document is too large');
 const value:unknown=JSON.parse(json);
 if(!value||typeof value!=='object'||Array.isArray(value))throw Error('Invalid recipe document');
 const doc=value as Record<string,unknown>;
 if(Object.keys(doc).some(k=>!['schema_version','name','steps'].includes(k))||doc.schema_version!==1||
  typeof doc.name!=='string'||!/^[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}$/.test(doc.name))throw Error('Invalid recipe name or schema version');
 return {schema_version:1,name:doc.name,steps:parseWorkflowSteps(JSON.stringify(doc.steps))};
}

export function removeWorkflowStep(steps:MeshStep[],id:string):MeshStep[]{
 const removed=steps.find(s=>s.id===id);
 if(!removed||steps.length===1||steps.some(s=>s.condition?.step===id))return steps;
 const next=steps.filter(s=>s.id!==id).map(s=>({...s,input:s.input===id?removed.input:s.input,operand:s.operand===id?removed.input:s.operand}));
 return next.some(s=>s.operation==='boolean_stl'&&s.input===s.operand)?steps:next;
}

export function addWorkflowStep(steps:MeshStep[],operation:MeshStep['operation']):MeshStep[]{
 if(steps.length>=16)return steps;
 let n=1;while(steps.some(s=>s.id==='step_'+n))n++;
 const input=operation==='svg_extrude'?'$source':[...steps].reverse().find(s=>isMeshOutput(s.operation))?.id??'$source';
 return [...steps,{id:'step_'+n,operation,input,scale:1,translation:[0,0,0],...(operation==='simplify_stl'?{target_triangles:10_000}:{}),...(operation==='quad_remesh'?{target_quads:1000,remesher:'autoremesher' as const}:{}),...(operation==='blender_mesh'?{engine_operation:'cleanup' as const,engine_settings:{merge_distance:0.01}}:{}),...(operation==='boolean_stl'?{operand:'$source',boolean_operation:'union' as const}:{}),...(operation==='generate_lods'?{lod_targets:[20_000,10_000,5_000]}:{}),...(operation==='add_base'?{base_shape:'rectangular' as const,base_margin:5,base_thickness:2}:{}),...(operation==='svg_extrude'?{width_mm:100,height_mm:3,bridge_mm:0}:{}),condition:null}];
}

export function WorkflowEditor({value,onChange}:{value:string;onChange:(value:string)=>void}){
 const parsed=useMemo(()=>{try{return {steps:parseWorkflowSteps(value),error:''}}catch(e){return {steps:[] as MeshStep[],error:String(e)}}},[value]);
 const steps=parsed.steps;
 function publish(next:MeshStep[]){onChange(JSON.stringify(next,null,2))}
 function update(index:number,patch:Partial<MeshStep>){
  let next=steps.map((s,i)=>i===index?{...s,...patch}:s);
  if(patch.operation==='simplify_stl')next[index]={...next[index],target_triangles:steps[index].target_triangles??10_000,target_quads:undefined,remesher:undefined,lod_targets:undefined,scale:1,translation:[0,0,0]};
  else if(patch.operation==='quad_remesh')next[index]={...next[index],target_triangles:undefined,target_quads:steps[index].target_quads??1000,remesher:steps[index].remesher??'autoremesher',lod_targets:undefined,scale:1,translation:[0,0,0]};
  else if(patch.operation==='blender_mesh')next[index]={...next[index],target_triangles:undefined,target_quads:undefined,remesher:undefined,lod_targets:undefined,base_shape:undefined,base_margin:undefined,base_thickness:undefined,width_mm:undefined,height_mm:undefined,bridge_mm:undefined,engine_operation:steps[index].engine_operation??'cleanup',engine_settings:steps[index].engine_settings??{merge_distance:0.01},scale:1,translation:[0,0,0]};
  else if(patch.operation==='boolean_stl')next[index]={...next[index],target_triangles:undefined,target_quads:undefined,remesher:undefined,lod_targets:undefined,base_shape:undefined,base_margin:undefined,base_thickness:undefined,width_mm:undefined,height_mm:undefined,bridge_mm:undefined,operand:steps[index].operand??'$source',boolean_operation:steps[index].boolean_operation??'union',scale:1,translation:[0,0,0]};
  else if(patch.operation==='generate_lods')next[index]={...next[index],target_triangles:undefined,target_quads:undefined,remesher:undefined,lod_targets:steps[index].lod_targets??[20_000,10_000,5_000],base_shape:undefined,base_margin:undefined,base_thickness:undefined,scale:1,translation:[0,0,0]};
  else if(patch.operation==='add_base')next[index]={...next[index],target_triangles:undefined,target_quads:undefined,remesher:undefined,lod_targets:undefined,base_shape:steps[index].base_shape??'rectangular',base_margin:steps[index].base_margin??5,base_thickness:steps[index].base_thickness??2,scale:1,translation:[0,0,0]};
  else if(patch.operation==='svg_extrude')next[index]={...next[index],target_triangles:undefined,target_quads:undefined,remesher:undefined,lod_targets:undefined,base_shape:undefined,base_margin:undefined,base_thickness:undefined,width_mm:steps[index].width_mm??100,height_mm:steps[index].height_mm??3,bridge_mm:steps[index].bridge_mm??0,scale:1,translation:[0,0,0]};
  else if(patch.operation)next[index]={...next[index],target_triangles:undefined,target_quads:undefined,remesher:undefined,engine_operation:undefined,engine_settings:undefined,max_surface_deviation:undefined,operand:undefined,boolean_operation:undefined,lod_targets:undefined,base_shape:undefined,base_margin:undefined,base_thickness:undefined,width_mm:undefined,height_mm:undefined,bridge_mm:undefined,...(['repair_stl','analyze_stl'].includes(patch.operation)?{scale:1,translation:[0,0,0]}:{})};
  if(patch.operation&&patch.operation!=='boolean_stl')next[index]={...next[index],operand:undefined,boolean_operation:undefined};
  if(patch.operation==='analyze_stl'){
   const old=steps[index];
   next=next.map((s,i)=>i>index?{...s,input:s.input===old.id?old.input:s.input,operand:s.operand===old.id?old.input:s.operand}:s);
   next[index]={...next[index],scale:1,translation:[0,0,0]};
  }
  publish(next);
 }
 if(parsed.error)return <p role="alert">{parsed.error}. Switch to JSON to correct the workflow.</p>;
 return <section aria-label="Visual workflow editor">
  <p>SVG extrusion accepts an SVG source as the first node. Later nodes receive the generated mesh or an earlier transform/simplification/LOD/repair/base output. A skipped mesh operation passes its input through. A skipped analysis has no measurement.</p>
  {steps.map((s,i)=><article className="panel" key={s.id}>
   <strong>{i+1}. {s.id}</strong>
   <label>Operation<select value={s.operation} disabled={steps.some(p=>p.condition?.step===s.id)} onChange={e=>update(i,{operation:e.target.value as MeshStep['operation']})}>
    <option value="transform_stl">Transform mesh</option><option value="simplify_stl">Simplify mesh</option><option value="quad_remesh">Quad remesh (optional engine)</option><option value="blender_mesh">Blender mesh processing (optional)</option><option value="boolean_stl">Boolean combine meshes</option><option value="generate_lods">Generate LOD set</option><option value="repair_stl">Conservative repair</option><option value="add_base">Add printable base</option><option value="svg_extrude">Extrude source SVG</option><option value="analyze_stl">Analyze mesh</option>
   </select></label>
   <label>Mesh input<select value={s.input} onChange={e=>update(i,{input:e.target.value})}>
    <option value="$source">Source mesh</option>{steps.slice(0,i).filter(p=>isMeshOutput(p.operation)).map(p=><option key={p.id} value={p.id}>{p.id}</option>)}
   </select></label>
   {s.operation==='boolean_stl'&&<fieldset><legend>Closed mesh Boolean</legend><label>Second mesh<select value={s.operand??'$source'} onChange={e=>update(i,{operand:e.target.value})}><option value="$source">Source mesh</option>{steps.slice(0,i).filter(p=>isMeshOutput(p.operation)).map(p=><option key={p.id} value={p.id}>{p.id}</option>)}</select></label><label>Operation<select value={s.boolean_operation??'union'} onChange={e=>update(i,{boolean_operation:e.target.value as MeshStep['boolean_operation']})}><option value="union">Union</option><option value="difference">Difference</option><option value="intersection">Intersection</option></select></label><p>Both inputs must be closed, oriented binary STL solids. Each input is limited to 50,000 triangles; originals are retained.</p></fieldset>}
   <label>Run when<select value={s.condition?.step??''} onChange={e=>update(i,{condition:e.target.value?{step:e.target.value,metric:'triangles',operator:'gt',value:0}:null})}>
    <option value="">Always</option>{steps.slice(0,i).filter(p=>p.operation==='analyze_stl').map(p=><option key={p.id} value={p.id}>{p.id} matches</option>)}
   </select></label>
   {s.condition&&<><label>Measurement<select value={s.condition.metric} onChange={e=>update(i,{condition:{...s.condition!,metric:e.target.value as WorkflowCondition['metric']}})}>
    <option value="triangles">Triangles</option><option value="degenerate_triangles">Degenerate triangles</option></select></label>
    <label>Comparison<select value={s.condition.operator} onChange={e=>update(i,{condition:{...s.condition!,operator:e.target.value as WorkflowCondition['operator']}})}>
      {WORKFLOW_CONDITION_OPERATORS.map(operator=><option key={operator.value} value={operator.value}>{operator.label}</option>)}</select></label>
    <label>Threshold<input type="number" min="0" max="2000000" value={s.condition.value} onChange={e=>update(i,{condition:{...s.condition!,value:Math.min(2_000_000,Math.max(0,Math.floor(Number(e.target.value))))}})}/></label></>}
   {s.operation==='transform_stl'&&<><label>Scale<input type="number" min="0.000001" max="1000000" step="any" value={s.scale}
    onChange={e=>update(i,{scale:Math.min(1_000_000,Math.max(0.000001,Number(e.target.value)))})}/></label>
    {(['X','Y','Z'] as const).map((axis,j)=><label key={axis}>Translation {axis}<input type="number" min="-1000000" max="1000000" step="any" value={s.translation[j]}
     onChange={e=>{const translation=[...s.translation] as MeshStep['translation'];translation[j]=Math.min(1_000_000,Math.max(-1_000_000,Number(e.target.value)));update(i,{translation})}}/></label>)}
   </>}
   {s.operation==='simplify_stl'&&<><label>Maximum triangle count<input type="number" min="1" max="49999" step="1" value={s.target_triangles??10_000}
    onChange={e=>update(i,{target_triangles:Math.min(49_999,Math.max(1,Math.floor(Number(e.target.value))))})}/></label><label>Maximum sampled surface deviation (source units, optional)<input type="number" min="0.000001" max="100000" step="any" value={s.max_surface_deviation??''} onChange={e=>update(i,{max_surface_deviation:e.target.value===''?undefined:Math.min(100000,Math.max(0.000001,Number(e.target.value)))})}/></label><p>An over-limit or unavailable sample fails output publication. This sampled metric is not a certified Hausdorff bound.</p></>}
   {s.operation==='quad_remesh'&&<fieldset><legend>Optional quad remesher</legend><label>Engine<select value={s.remesher??'autoremesher'} onChange={e=>update(i,{remesher:e.target.value as MeshStep['remesher']})}><option value="autoremesher">AutoRemesher</option><option value="instant_meshes">Instant Meshes</option><option value="blender">Blender QuadriFlow</option></select></label><label>Target quad faces<input type="number" min="4" max="25000" step="1" value={s.target_quads??1000} onChange={e=>update(i,{target_quads:Math.min(25000,Math.max(4,Math.floor(Number(e.target.value))))})}/></label><label>Maximum sampled surface deviation (source units, optional)<input type="number" min="0.000001" max="100000" step="any" value={s.max_surface_deviation??''} onChange={e=>update(i,{max_surface_deviation:e.target.value===''?undefined:Math.min(100000,Math.max(0.000001,Number(e.target.value)))})}/></label><p>Requires the optional engine to be installed on the configured worker. Output is converted to STL. A requested deviation limit fails closed if sampling is unavailable; the sampled metric is not a certified Hausdorff bound.</p></fieldset>}
   {s.operation==='blender_mesh'&&<fieldset><legend>Optional Blender processing</legend><label>Operation<select value={s.engine_operation??'cleanup'} onChange={e=>{const op=e.target.value as BlenderOperation;const settings:Record<string,number|number[]>={decimate:{ratio:0.5},smooth:{factor:0.5,iterations:1},transform:{translation:[0,0,0],rotation_radians:[0,0,0],scale:[1,1,1]},uv_unwrap:{island_margin:0.02},cleanup:{merge_distance:0.01}}[op] as Record<string,number|number[]>;update(i,{engine_operation:op,engine_settings:settings})}}><option value="cleanup">Merge nearby vertices and recalculate normals</option><option value="decimate">Decimate</option><option value="smooth">Smooth</option><option value="transform">Transform</option><option value="uv_unwrap">Smart UV unwrap</option></select></label>
    {s.engine_operation==='cleanup'&&<label>Merge distance (source units)<input type="number" min="0" max="50" step="any" value={Number(s.engine_settings?.merge_distance??0.01)} onChange={e=>update(i,{engine_settings:{merge_distance:Math.min(50,Math.max(0,Number(e.target.value)))}})}/></label>}
    {s.engine_operation==='decimate'&&<label>Keep ratio<input type="number" min="0.01" max="1" step="any" value={Number(s.engine_settings?.ratio??0.5)} onChange={e=>update(i,{engine_settings:{ratio:Math.min(1,Math.max(0.01,Number(e.target.value)))}})}/></label>}
    {s.engine_operation==='smooth'&&<><label>Factor<input type="number" min="-1" max="1" step="any" value={Number(s.engine_settings?.factor??0.5)} onChange={e=>update(i,{engine_settings:{factor:Math.min(1,Math.max(-1,Number(e.target.value))),iterations:Number(s.engine_settings?.iterations??1)}})}/></label><label>Iterations<input type="number" min="1" max="10" step="1" value={Number(s.engine_settings?.iterations??1)} onChange={e=>update(i,{engine_settings:{factor:Number(s.engine_settings?.factor??0.5),iterations:Math.min(10,Math.max(1,Math.floor(Number(e.target.value))))}})}/></label></>}
    {s.engine_operation==='uv_unwrap'&&<label>UV island margin<input type="number" min="0" max="0.5" step="any" value={Number(s.engine_settings?.island_margin??0.02)} onChange={e=>update(i,{engine_settings:{island_margin:Math.min(0.5,Math.max(0,Number(e.target.value)))}})}/></label>}
    {s.engine_operation==='transform'&&<>{(['translation','rotation_radians','scale'] as const).map((key)=><fieldset key={key}><legend>{key==='rotation_radians'?'Rotation (radians)':key==='translation'?'Translation (source units)':'Scale'}</legend>{(['X','Y','Z'] as const).map((axis,j)=><label key={axis}>{axis}<input type="number" step="any" value={Number((s.engine_settings?.[key] as number[]|undefined)?.[j]??(key==='scale'?1:0))} onChange={e=>{const vector=[...((s.engine_settings?.[key] as number[]|undefined)??(key==='scale'?[1,1,1]:[0,0,0]))];vector[j]=Number(e.target.value);update(i,{engine_settings:{...s.engine_settings,[key]:vector}})}}/></label>)}</fieldset>)}<p>Applies Blender object-space translation, rotation in radians and scale.</p></>}
    {s.engine_operation!=='uv_unwrap'&&<label>Maximum sampled surface deviation (source units, optional)<input type="number" min="0.000001" max="100000" step="any" value={s.max_surface_deviation??''} onChange={e=>update(i,{max_surface_deviation:e.target.value===''?undefined:Math.min(100000,Math.max(0.000001,Number(e.target.value)))})}/></label>}<p>Optional local engine. Settings are bounded; validated output becomes a new artifact and the source is retained. A requested deviation limit fails closed if sampling is unavailable; the sampled metric is not a certified Hausdorff bound.</p></fieldset>}
   {s.operation==='generate_lods'&&<fieldset><legend>LOD triangle ceilings, highest to lowest</legend>{(s.lod_targets??[]).map((target,j)=><label key={j}>LOD {j+1} maximum triangles<input type="number" min="1" max="49999" step="1" value={target}
    onChange={e=>{const levels=[...(s.lod_targets??[])];const previous=j===0?50_000:levels[j-1];const following=j===levels.length-1?0:levels[j+1];levels[j]=Math.min(previous-1,Math.max(following+1,Math.floor(Number(e.target.value))));update(i,{lod_targets:levels})}}/></label>)}<label>Maximum sampled surface deviation from source (source units, optional)<input type="number" min="0.000001" max="100000" step="any" value={s.max_surface_deviation??''} onChange={e=>update(i,{max_surface_deviation:e.target.value===''?undefined:Math.min(100000,Math.max(0.000001,Number(e.target.value)))})}/></label><p>Every LOD is checked against the original step input. Any exceeded or unavailable sample prevents publication of the staged LOD set. The metric is not a certified Hausdorff bound.</p></fieldset>}
   {s.operation==='add_base'&&<fieldset><legend>Printable base geometry</legend><label>Shape<select value={s.base_shape??'rectangular'} onChange={e=>update(i,{base_shape:e.target.value as 'rectangular'|'circular'})}><option value="rectangular">Rectangular</option><option value="circular">Circular</option></select></label>
    <label>Per-side margin (model units)<input type="number" min="0" max="100" step="any" value={s.base_margin??5} onChange={e=>update(i,{base_margin:Math.min(100,Math.max(0,Number(e.target.value)))})}/></label>
    <label>Thickness (model units)<input type="number" min="0.1" max="50" step="any" value={s.base_thickness??2} onChange={e=>update(i,{base_thickness:Math.min(50,Math.max(0.1,Number(e.target.value)))})}/></label></fieldset>}
   {s.operation==='svg_extrude'&&<fieldset><legend>SVG extrusion</legend><label>Width (mm)<input type="number" min="1" max="500" step="any" value={s.width_mm??100} onChange={e=>update(i,{width_mm:Math.min(500,Math.max(1,Number(e.target.value)))})}/></label>
    <label>Depth (mm)<input type="number" min="0.1" max="100" step="any" value={s.height_mm??3} onChange={e=>update(i,{height_mm:Math.min(100,Math.max(0.1,Number(e.target.value)))})}/></label>
    <label>Bridge width (mm)<input type="number" min="0" max="10" step="any" value={s.bridge_mm??0} onChange={e=>update(i,{bridge_mm:Math.min(10,Math.max(0,Number(e.target.value)))})}/></label></fieldset>}
   <button className="secondary" disabled={steps.length===1||steps.some(p=>p.condition?.step===s.id)} onClick={()=>publish(removeWorkflowStep(steps,s.id))}>Remove node</button>
  </article>)}
  <div className="view-angles">{(['transform_stl','simplify_stl','quad_remesh','blender_mesh','boolean_stl','generate_lods','repair_stl','add_base','svg_extrude','analyze_stl'] as const).map(op=><button key={op} disabled={steps.length>=16||(op==='svg_extrude'&&steps.length>0)||(op==='boolean_stl'&&!steps.some(s=>isMeshOutput(s.operation)))}
   onClick={()=>publish(addWorkflowStep(steps,op))}>Add {op==='transform_stl'?'transform':op==='simplify_stl'?'simplification':op==='quad_remesh'?'quad remesh':op==='blender_mesh'?'Blender processing':op==='boolean_stl'?'Boolean':op==='generate_lods'?'LOD set':op==='repair_stl'?'repair':op==='add_base'?'base':op==='svg_extrude'?'SVG extrusion':'analysis'}</button>)}</div>
 </section>;
}
