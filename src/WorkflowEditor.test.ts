import {describe,expect,it} from 'vitest';
import {addWorkflowStep,parseWorkflowSteps,removeWorkflowStep} from './WorkflowEditor';

describe('mesh workflow editing',()=>{
 it('validates typed connections and transform bounds',()=>{
  const valid=parseWorkflowSteps(JSON.stringify([{id:'move',operation:'transform_stl',scale:2},{id:'check',operation:'analyze_stl',input:'move'}]));
  expect(valid[1].translation).toEqual([0,0,0]);
  expect(()=>parseWorkflowSteps('[{"id":"a","operation":"analyze_stl"},{"id":"b","operation":"transform_stl","input":"a"}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"a","operation":"transform_stl","scale":0}]')).toThrow();
  expect(()=>parseWorkflowSteps('[{"id":"a","operation":"analyze_stl","unexpected":1}]')).toThrow();
 });
 it('branches from transforms and reconnects removed nodes to their input',()=>{
  const initial=parseWorkflowSteps('[{"id":"move","operation":"transform_stl"},{"id":"check","operation":"analyze_stl","input":"move"}]');
  const added=addWorkflowStep(initial,'transform_stl');
  expect(added[2].input).toBe('move');
  const removed=removeWorkflowStep(added,'move');
  expect(removed.map(s=>s.input)).toEqual(['$source','$source']);
  expect(parseWorkflowSteps(JSON.stringify(removed))).toEqual(removed);
 });
});
