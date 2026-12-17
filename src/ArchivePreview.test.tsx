// @vitest-environment jsdom
import {act} from 'react';
import {createRoot,type Root} from 'react-dom/client';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import type {PreviewModel} from './Preview';
import {ArchiveThumbnail} from './ArchivePreview';

const tauri=vi.hoisted(()=>({invoke:vi.fn()}));
vi.mock('@tauri-apps/api/core',()=>({invoke:tauri.invoke}));

describe('archive thumbnail indexing cancellation',()=>{
 let container:HTMLDivElement;
 let root:Root|undefined;

 beforeEach(async()=>{
  vi.clearAllMocks();
  (globalThis as typeof globalThis&{IS_REACT_ACT_ENVIRONMENT:boolean}).IS_REACT_ACT_ENVIRONMENT=true;
  container=document.createElement('div');
  document.body.appendChild(container);
  root=createRoot(container);
  vi.spyOn(window.crypto,'randomUUID').mockReturnValue('archive-index-ui-test-001');
  tauri.invoke.mockImplementation((command:string)=>{
   if(command==='cached_archive_members')return new Promise(()=>{});
   return Promise.resolve(false);
  });
 });

 afterEach(async()=>{
  const mounted=root;
  if(mounted){await act(async()=>mounted.unmount());root=undefined}
  container.remove();
  vi.restoreAllMocks();
 });

 it('cancels the active index request when the preview is removed',async()=>{
  const model={id:7,format:'zip',available:true,modified_at:'stamp',size_bytes:1024,archive_source_hash:null} as unknown as PreviewModel;
  await act(async()=>root!.render(<ArchiveThumbnail model={model}/>));
  expect(tauri.invoke).toHaveBeenCalledWith('cached_archive_members',{
   id:7,requestId:'archive-index-ui-test-001',
  });

  const mounted=root!;
  await act(async()=>mounted.unmount());
  root=undefined;
  expect(tauri.invoke).toHaveBeenCalledWith('cancel_archive_index',{
   requestId:'archive-index-ui-test-001',
  });
 });
});
