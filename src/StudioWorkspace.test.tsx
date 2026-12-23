import {describe, expect, it, vi} from 'vitest';
import {renderToStaticMarkup} from 'react-dom/server';
import {StudioWorkspace, validStudioTransform, filterPrintTemplates} from './StudioWorkspace';

vi.mock('./Printing',()=>({Printing:()=>null}));
vi.mock('./BackgroundActivity',()=>({BackgroundActivity:()=>null}));

describe('Studio workspace',()=>{
 it('filters print presets by name, ID and favorites',()=>{
  const presets=[{id:'X02',name:'Keychain',version:1,editor:'keychain',description:'Offset hole'},
   {id:'X03',name:'Nameplate',version:1,editor:'nameplate',description:'Embossed text'},
   {id:'X05',name:'Coaster',version:1,editor:'coaster',description:'Raised rim'},
   {id:'X06',name:'Lightbox diffuser panel',version:1,editor:'lightbox',description:'Grayscale backlit diffuser'},
   {id:'X07',name:'Layered filament relief',version:1,editor:'layered_relief',description:'Multicolor 3MF relief'},
   {id:'X12',name:'Stencil',version:1,editor:'stencil',description:'Closed SVG outline to STL or 3MF'},
   {id:'X11',name:'Gridfinity organizer',version:1,editor:'gridfinity',description:'Grid compatible organizer'},
   {id:'X13',name:'Multicolor logo',version:1,editor:'multicolor_logo',description:'Palette-separated logo plaque'}];
  expect(filterPrintTemplates(presets,' x02 ',[],false)).toEqual([presets[0]]);
  expect(filterPrintTemplates(presets,'TEXT',[],false)).toEqual([presets[1]]);
  expect(filterPrintTemplates(presets,' x05 ',[],false)).toEqual([presets[2]]);
  expect(filterPrintTemplates(presets,' lightbox ',[],false)).toEqual([presets[3]]);
  expect(filterPrintTemplates(presets,'filament',[],false)).toEqual([presets[4]]);
  expect(filterPrintTemplates(presets,'x12',[],false)).toEqual([presets[5]]);
  expect(filterPrintTemplates(presets,'x11',[],false)).toEqual([presets[6]]);
  expect(filterPrintTemplates(presets,'x13',[],false)).toEqual([presets[7]]);
  expect(filterPrintTemplates(presets,'',['print:X03'],true)).toEqual([presets[1]]);
 });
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
