import {describe,expect,it} from 'vitest';
import {addWorkflowStep,parseWorkflowSteps,removeWorkflowStep,parseRecipeDocument,WORKFLOW_CONDITION_OPERATORS} from './WorkflowEditor';

describe('mesh workflow editing',()=>{
 it('imports versioned recipe documents with validated steps',()=>{
  const doc={schema_version:1,name:'Inspect model',steps:[{id:'inspect',operation:'analyze_stl'}]};
  expect(parseRecipeDocument(JSON.stringify(doc)).steps[0].input).toBe('$source');
  expect(()=>parseRecipeDocument(JSON.stringify({...doc,schema_version:2}))).toThrow();
  expect(()=>parseRecipeDocument(JSON.stringify({...doc,name:'../bad'}))).toThrow();
  expect(()=>parseRecipeDocument(JSON.stringify({...doc,steps:[]}))).toThrow();
 });
 it('validates typed connections and transform bounds',()=>{
  const valid=parseWorkflowSteps(JSON.stringify([{id:'move',operation:'transform_stl',scale:2},{id:'check',operation:'analyze_stl',input:'move'}]));
  expect(valid[1].translation).toEqual([0,0,0]);
  expect(()=>parseWorkflowSteps('[{"id":"a","operation":"analyze_stl"},{"id":"b","operation":"transform_stl","input":"a"}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"a","operation":"transform_stl","scale":0}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"a","operation":"analyze_stl","unexpected":1}]')).toThrow();
 });
 it('adds bounded simplification outputs as mesh connections for batch workflows',()=>{
  const steps=parseWorkflowSteps(JSON.stringify([{id:'reduce',operation:'simplify_stl',target_triangles:500},
   {id:'check',operation:'analyze_stl',input:'reduce'}]));
  expect(steps[0].target_triangles).toBe(500);
  expect(addWorkflowStep(steps,'simplify_stl').at(-1)?.target_triangles).toBe(10_000);
  expect(()=>parseWorkflowSteps('[{"id":"reduce","operation":"simplify_stl","target_triangles":50000}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"check","operation":"analyze_stl","target_triangles":500}]')).toThrow();
 });
 it('adds optional quad remeshing to durable mesh workflows with bounded engine selection',()=>{
  const steps=parseWorkflowSteps(JSON.stringify([{id:'remesh',operation:'quad_remesh',target_quads:150,remesher:'instant_meshes'},
   {id:'check',operation:'analyze_stl',input:'remesh'}]));
  expect(steps[0].target_quads).toBe(150);
  expect(steps[1].input).toBe('remesh');
  expect(addWorkflowStep([], 'quad_remesh')[0]).toMatchObject({target_quads:1000,remesher:'autoremesher'});
  expect(()=>parseWorkflowSteps('[{"id":"remesh","operation":"quad_remesh","target_quads":3}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"remesh","operation":"quad_remesh","target_quads":100,"remesher":"unknown"}]')).toThrow();
 });
 it('adds Blender processing steps with validated settings and reusable mesh output',()=>{
  const steps=parseWorkflowSteps(JSON.stringify([
   {id:'clean',operation:'blender_mesh',engine_operation:'cleanup',engine_settings:{merge_distance:0.01}},
   {id:'smooth',operation:'blender_mesh',input:'clean',engine_operation:'smooth',engine_settings:{factor:0.5,iterations:2}},
   {id:'check',operation:'analyze_stl',input:'smooth'}]));
  expect(steps[2].input).toBe('smooth');
  expect(addWorkflowStep(steps,'blender_mesh').at(-1)).toMatchObject({input:'smooth',engine_operation:'cleanup',engine_settings:{merge_distance:0.01}});
  expect(()=>parseWorkflowSteps('[{"id":"clean","operation":"blender_mesh","engine_operation":"cleanup","engine_settings":{"merge_distance":51}}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"clean","operation":"blender_mesh","engine_operation":"uv_unwrap","engine_settings":{"merge_distance":0.1}}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"clean","operation":"blender_mesh","engine_operation":"cleanup"}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"move","operation":"blender_mesh","engine_operation":"transform","engine_settings":{"translation":[0,0,0],"rotation_radians":[0,0,0],"scale":[1,0,1]}}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"uv","operation":"blender_mesh","engine_operation":"uv_unwrap","engine_settings":{"island_margin":0.02}},{"id":"check","operation":"analyze_stl","input":"uv"}]')).toThrow();
  expect(parseWorkflowSteps('[{"id":"remesh","operation":"quad_remesh","target_quads":100,"max_surface_deviation":0.25}]')[0].max_surface_deviation).toBe(0.25);
  expect(parseWorkflowSteps('[{"id":"lowpoly","operation":"simplify_stl","target_triangles":100,"max_surface_deviation":0.5}]')[0].max_surface_deviation).toBe(0.5);
  expect(parseWorkflowSteps('[{"id":"lods","operation":"generate_lods","lod_targets":[100,50],"max_surface_deviation":0.75}]')[0].max_surface_deviation).toBe(0.75);
  expect(()=>parseWorkflowSteps('[{"id":"check","operation":"analyze_stl","max_surface_deviation":1}]')).toThrow();
 });
 it('validates Boolean workflow inputs and exposes the result to later mesh steps',()=>{
  const steps=parseWorkflowSteps(JSON.stringify([
   {id:'scaled',operation:'transform_stl',scale:2},
   {id:'combine',operation:'boolean_stl',input:'scaled',operand:'$source',boolean_operation:'union'},
   {id:'check',operation:'analyze_stl',input:'combine'}]));
  expect(steps[1]).toMatchObject({operation:'boolean_stl',input:'scaled',operand:'$source',boolean_operation:'union'});
  expect(removeWorkflowStep(steps,'scaled')).toEqual(steps);
  expect(addWorkflowStep(steps.slice(0,1),'boolean_stl')[1]).toMatchObject({input:'scaled',operand:'$source',boolean_operation:'union'});
  expect(()=>parseWorkflowSteps('[{"id":"scaled","operation":"transform_stl","scale":2},{"id":"bad","operation":"boolean_stl","input":"scaled","operand":"missing","boolean_operation":"union"}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"scaled","operation":"transform_stl","scale":2},{"id":"bad","operation":"boolean_stl","input":"scaled","operand":"scaled","boolean_operation":"difference"}]')).toThrow();
 });
 it('validates a strictly descending bounded LOD set and exposes it as a mesh output',()=>{
  const steps=parseWorkflowSteps(JSON.stringify([{id:'levels',operation:'generate_lods',lod_targets:[20000,10000,5000]},
   {id:'check',operation:'analyze_stl',input:'levels'}]));
  expect(steps[0].lod_targets).toEqual([20000,10000,5000]);
  expect(addWorkflowStep(steps,'generate_lods').at(-1)?.lod_targets).toEqual([20000,10000,5000]);
  expect(()=>parseWorkflowSteps('[{"id":"levels","operation":"generate_lods","lod_targets":[500,500]}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"levels","operation":"generate_lods","lod_targets":[500]}]')).toThrow();
 });
 it('exposes conservative repair as a source-preserving mesh output',()=>{
  const steps=parseWorkflowSteps('[{"id":"repair","operation":"repair_stl"},{"id":"check","operation":"analyze_stl","input":"repair"}]');
  expect(steps[1].input).toBe('repair');
  expect(addWorkflowStep(steps,'repair_stl').at(-1)?.input).toBe('repair');
  expect(()=>parseWorkflowSteps('[{"id":"repair","operation":"repair_stl","translation":[1,0,0]}]')).toThrow();
 });
 it('validates dimensioned printable bases and connects their output',()=>{
  const steps=parseWorkflowSteps('[{"id":"base","operation":"add_base","base_shape":"rectangular","base_margin":5,"base_thickness":2}]');
  expect(steps[0].base_shape).toBe('rectangular');
  expect(addWorkflowStep(steps,'add_base').at(-1)?.base_thickness).toBe(2);
  expect(()=>parseWorkflowSteps('[{"id":"base","operation":"add_base","base_shape":"rectangular","base_margin":-1,"base_thickness":2}]')).toThrow();
 });
 it('validates bounded SVG extrusion as the first source-producing node',()=>{
  const steps=parseWorkflowSteps('[{"id":"extrude","operation":"svg_extrude","width_mm":120,"height_mm":3,"bridge_mm":1},{"id":"check","operation":"analyze_stl","input":"extrude"}]');
  expect(steps[0].width_mm).toBe(120);
  expect(steps[1].input).toBe('extrude');
  expect(addWorkflowStep([], 'svg_extrude')[0].height_mm).toBe(3);
  expect(()=>parseWorkflowSteps('[{"id":"extrude","operation":"svg_extrude","width_mm":501,"height_mm":3,"bridge_mm":0}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"move","operation":"transform_stl"},{"id":"extrude","operation":"svg_extrude","width_mm":120,"height_mm":3,"bridge_mm":0}]')).toThrow();
 });
 it('branches from transforms and reconnects removed nodes to their input',()=>{
  const initial=parseWorkflowSteps('[{"id":"move","operation":"transform_stl"},{"id":"check","operation":"analyze_stl","input":"move"}]');
  const added=addWorkflowStep(initial,'transform_stl');
  expect(added[2].input).toBe('move');
  const removed=removeWorkflowStep(added,'move');
  expect(removed.map(s=>s.input)).toEqual(['$source','$source']);
  expect(parseWorkflowSteps(JSON.stringify(removed))).toEqual(removed);
 });
 it('requires earlier analysis for conditions and protects referenced nodes',()=>{
  expect(WORKFLOW_CONDITION_OPERATORS).toEqual([
   {value:'gt',label:'Greater than'},
   {value:'gte',label:'Greater than or equal to'},
   {value:'lt',label:'Less than'},
   {value:'lte',label:'Less than or equal to'},
   {value:'eq',label:'Equal to'},
  ]);
  const steps=parseWorkflowSteps(JSON.stringify([{id:'measure',operation:'analyze_stl'},
   {id:'move',operation:'transform_stl',condition:{step:'measure',metric:'triangles',operator:'gt',value:10}}]));
  expect(steps[1].condition?.step).toBe('measure');
  for(const operator of ['gte','lte'] as const){
   const bounded=parseWorkflowSteps(JSON.stringify([{id:'measure',operation:'analyze_stl'},
    {id:'move',operation:'transform_stl',condition:{step:'measure',metric:'triangles',operator,value:10}}]));
   expect(bounded[1].condition?.operator).toBe(operator);
  }
  expect(removeWorkflowStep(steps,'measure')).toEqual(steps);
  expect(()=>parseWorkflowSteps(JSON.stringify([{id:'move',operation:'transform_stl',condition:{step:'missing',metric:'triangles',operator:'gt',value:1}}]))).toThrow();
 });
});
