import {describe, expect, it, vi} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import {StudioWorkspace, validStudioTransform} from './StudioWorkspace';

vi.mock('./Printing',()=>({Printing:()=>null}));
vi.mock('./BackgroundActivity',()=>({BackgroundActivity:()=>null}));

describe('Studio workspace',()=>{
 it('starts disconnected and communicates unavailable generation',()=>{
  const html=renderToStaticMarkup(<StudioWorkspace/>);
  expect(html).toContain('Connect local processing service');
  expect(html).toContain('No generation provider');
  expect(html).toContain('Processing Center');
  expect(html).not.toContain('Local CPU worker connected');
 });
 it('bounds transform parameters',()=>{
  expect(validStudioTransform(2,[0,-10,4])).toBe(true);
  expect(validStudioTransform(0,[0,0,0])).toBe(false);
  expect(validStudioTransform(Infinity,[0,0,0])).toBe(false);
  expect(validStudioTransform(1,[NaN,0,0])).toBe(false);
  expect(validStudioTransform(1,[0,0])).toBe(false);
  expect(validStudioTransform(1,[1_000_001,0,0])).toBe(false);
 });
});
