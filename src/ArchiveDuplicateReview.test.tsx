// @vitest-environment jsdom
import {act} from 'react';
import {createRoot,type Root} from 'react-dom/client';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {ArchiveDuplicateReview} from './ArchiveDuplicateReview';

const tauri=vi.hoisted(()=>({invoke:vi.fn()}));
vi.mock('@tauri-apps/api/core',()=>({invoke:tauri.invoke}));

describe('archive duplicate cancellation',()=>{
 let container:HTMLDivElement;
 let root:Root;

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
  await act(async()=>root.render(<ArchiveDuplicateReview/>));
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
});
