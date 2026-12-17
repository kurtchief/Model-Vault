// @vitest-environment jsdom
import {act} from 'react';
import {createRoot,type Root} from 'react-dom/client';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {ArchiveDuplicateReview} from './ArchiveDuplicateReview';

const tauri=vi.hoisted(()=>({invoke:vi.fn()}));
vi.mock('@tauri-apps/api/core',()=>({invoke:tauri.invoke}));
const desktopEvents=vi.hoisted(()=>({listen:vi.fn()}));
vi.mock('@tauri-apps/api/event',()=>({listen:desktopEvents.listen}));

describe('archive duplicate cancellation',()=>{
 let container:HTMLDivElement;
 let root:Root;
 let progressListener:(event:{payload:{request_id:string;completed_members:number;current_member:string;member_bytes:number;member_size:number;member_complete:boolean}})=>void;

 beforeEach(async()=>{
  vi.clearAllMocks();
  (globalThis as typeof globalThis&{IS_REACT_ACT_ENVIRONMENT:boolean}).IS_REACT_ACT_ENVIRONMENT=true;
  container=document.createElement('div');
  document.body.appendChild(container);
  root=createRoot(container);
  vi.spyOn(window.crypto,'randomUUID').mockReturnValue('archive-member-hash-ui-001');
  tauri.invoke.mockImplementation((command:string)=>{
   if(command==='archive_duplicate_matches')return Promise.resolve([]);
   return Promise.resolve(true);
  });
  desktopEvents.listen.mockImplementation((_name:string,callback:typeof progressListener)=>{
   progressListener=callback;
   return Promise.resolve(()=>{});
  });
  await act(async()=>{root.render(<ArchiveDuplicateReview/>);await Promise.resolve()});
 });

 afterEach(async()=>{
  await act(async()=>root.unmount());
  container.remove();
  vi.restoreAllMocks();
 });

 it('cancels the active archive request and reports transactional preservation',async()=>{
  let rejectHash:(reason:string)=>void=()=>{};
  tauri.invoke.mockImplementation((command:string)=>{
   if(command==='archive_duplicate_matches')return Promise.resolve([]);
   if(command==='hash_archive_members')return new Promise((_resolve,reject)=>{rejectHash=reject});
   return Promise.resolve(true);
  });

  await act(async()=>{
   container.querySelector<HTMLButtonElement>('button')!.click();
   await Promise.resolve();
  });
  expect(tauri.invoke).toHaveBeenCalledWith('hash_archive_members',{
   after:0,requestId:'archive-member-hash-ui-001',
  });

  const cancel=Array.from(container.querySelectorAll('button')).find(button=>button.textContent==='Cancel analysis')!;
  await act(async()=>cancel.click());
  expect(tauri.invoke).toHaveBeenCalledWith('cancel_archive_member_hashes',{
   requestId:'archive-member-hash-ui-001',
  });

  await act(async()=>{
   rejectHash('Archive duplicate hashing cancelled');
   await new Promise(resolve=>setTimeout(resolve,0));
  });
  expect(container.querySelector('[role="status"]')?.textContent).toContain('active archive published no partial hashes');
 });

 it('shows request-scoped member progress without accepting stale events',async()=>{
  tauri.invoke.mockImplementation((command:string)=>{
   if(command==='archive_duplicate_matches')return Promise.resolve([]);
   if(command==='hash_archive_members')return new Promise(()=>{});
   return Promise.resolve(true);
  });

  await act(async()=>{container.querySelector<HTMLButtonElement>('button')!.click();await Promise.resolve()});
  await act(async()=>progressListener({payload:{
   request_id:'archive-member-hash-ui-001',completed_members:2,current_member:'part.stl',member_bytes:65536,member_size:131072,member_complete:false,
  }}));

  const progress=container.querySelector<HTMLProgressElement>('progress')!;
  expect(progress.getAttribute('aria-label')).toBe('Hashing archive member part.stl');
  expect(progress.value).toBe(65536);
  expect(container.textContent).toContain('65,536 / 131,072 bytes');

  await act(async()=>progressListener({payload:{
   request_id:'older-archive-hash-request',completed_members:1,current_member:'stale.stl',member_bytes:10,member_size:20,member_complete:false,
  }}));
  expect(container.querySelector('progress')?.getAttribute('aria-label')).toBe('Hashing archive member part.stl');
 });
});
