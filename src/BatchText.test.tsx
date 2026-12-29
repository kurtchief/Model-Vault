// @vitest-environment jsdom
import {act} from 'react';
import {createRoot,type Root} from 'react-dom/client';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {BatchText} from './BatchText';

const tauri=vi.hoisted(()=>({invoke:vi.fn()}));
vi.mock('@tauri-apps/api/core',()=>({invoke:tauri.invoke}));

describe('batch text editor',()=>{
 let container:HTMLDivElement;
 let root:Root;
 const onChange=vi.fn();

 beforeEach(async()=>{
  vi.clearAllMocks();
  (globalThis as typeof globalThis&{IS_REACT_ACT_ENVIRONMENT:boolean}).IS_REACT_ACT_ENVIRONMENT=true;
  container=document.createElement('div');
  document.body.appendChild(container);
  root=createRoot(container);
  vi.spyOn(window,'confirm').mockReturnValue(true);
  vi.spyOn(window,'alert').mockImplementation(()=>{});
  await act(async()=>root.render(<BatchText ids={[4,8]} onChange={onChange}/>));
 });

 afterEach(async()=>{
  await act(async()=>root.unmount());
  container.remove();
  vi.restoreAllMocks();
 });

 async function enterDescription(value:string){
  const input=container.querySelector<HTMLInputElement>('[aria-label="Batch description"]')!;
  await act(async()=>{
   const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value')?.set;
   setter?.call(input,value);
   input.dispatchEvent(new Event('input',{bubbles:true}));
  });
 }

 it('disables empty edits and sends the selected models in one confirmed request',async()=>{
  tauri.invoke.mockResolvedValue(undefined);
  const button=container.querySelector<HTMLButtonElement>('button')!;
  expect(button.disabled).toBe(true);
  await enterDescription('replacement description');
  expect(button.disabled).toBe(false);
  await act(async()=>{
   button.click();
   await new Promise(resolve=>setTimeout(resolve,0));
  });

  expect(window.confirm).toHaveBeenCalledWith('Apply text to selected models?');
  expect(tauri.invoke).toHaveBeenCalledWith('batch_text',{
   ids:[4,8],description:'replacement description',notes:null,append:true,
  });
  expect(onChange).toHaveBeenCalledOnce();
  expect(container.querySelector('[role="status"]')?.textContent).toContain('2 selected model(s)');
 });

 it('prevents repeated submissions while a batch request is pending',async()=>{
  let finish:()=>void=()=>{};
  tauri.invoke.mockReturnValue(new Promise<void>(resolve=>{finish=resolve}));
  await enterDescription('reviewed');
  const button=container.querySelector<HTMLButtonElement>('button')!;
  await act(async()=>button.click());
  expect(button.disabled).toBe(true);
  expect(button.textContent).toBe('Applying…');
  expect(tauri.invoke).toHaveBeenCalledTimes(1);
  await act(async()=>{
   finish();
   await new Promise(resolve=>setTimeout(resolve,0));
  });
  expect(button.disabled).toBe(false);
 });

 it('announces backend errors without a blocking alert',async()=>{
  tauri.invoke.mockRejectedValue('One or more selected models no longer exist');
  await enterDescription('reviewed');
  const button=container.querySelector<HTMLButtonElement>('button')!;
  await act(async()=>{
   button.click();
   await new Promise(resolve=>setTimeout(resolve,0));
  });

  expect(container.querySelector('[role="alert"]')?.textContent).toBe('One or more selected models no longer exist');
  expect(window.alert).not.toHaveBeenCalled();
  expect(onChange).not.toHaveBeenCalled();
 });

 it('does not call the backend if the user declines confirmation',async()=>{
  vi.mocked(window.confirm).mockReturnValue(false);
  await enterDescription('reviewed');
  await act(async()=>container.querySelector('button')!.click());
  expect(tauri.invoke).not.toHaveBeenCalled();
  expect(onChange).not.toHaveBeenCalled();
 });
});
