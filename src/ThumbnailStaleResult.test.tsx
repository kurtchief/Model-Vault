// @vitest-environment jsdom
import {act} from 'react';
import {createRoot,type Root} from 'react-dom/client';
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import type {PreviewModel} from './Preview';

const tauri=vi.hoisted(()=>({invoke:vi.fn()}));
const workers=vi.hoisted(()=>({
 backgroundThumbnailSupported:vi.fn(()=>true),
 workerGeometry:vi.fn(),
 workerRender:vi.fn(),
}));
vi.mock('@tauri-apps/api/core',()=>({invoke:tauri.invoke}));
vi.mock('./ThumbnailGeometry',()=>workers);

import {Thumbnail} from './Preview';
import {thumbnailKey} from './ThumbnailCacheKey';

function deferred<T>(){
 let resolve!:(value:T)=>void;
 const promise=new Promise<T>(done=>{resolve=done});
 return {promise,resolve};
}

describe('thumbnail result revision races',()=>{
 let container:HTMLDivElement;
 let root:Root|undefined;
 let oldKey:string;

 beforeEach(()=>{
  vi.useFakeTimers();
  vi.clearAllMocks();
  (globalThis as typeof globalThis&{IS_REACT_ACT_ENVIRONMENT:boolean}).IS_REACT_ACT_ENVIRONMENT=true;
  vi.stubGlobal('IntersectionObserver',class {
   constructor(private readonly callback:IntersectionObserverCallback){}
   observe(target:Element){this.callback([{isIntersecting:true,target} as IntersectionObserverEntry],this as unknown as IntersectionObserver)}
   disconnect(){}
   unobserve(){}
   takeRecords(){return []}
  });
  container=document.createElement('div');
  document.body.appendChild(container);
  root=createRoot(container);
  const oldModel:PreviewModel={id:501,name:'part.stl',format:'stl',available:true,size_bytes:42,modified_at:'unchanged',location_id:9,thumbnail_revision:3};
  oldKey=thumbnailKey(oldModel);
  tauri.invoke.mockImplementation(async(command:string,args?:{key?:string})=>{
   if(command==='cached_thumbnail')return null;
   if(command==='cache_thumbnail'&&args?.key===oldKey)throw Error('Thumbnail revision is stale');
   return null;
  });
 });

 afterEach(async()=>{
  if(root){await act(async()=>root!.unmount());root=undefined}
  container.remove();
  vi.unstubAllGlobals();
  vi.useRealTimers();
 });

 it('does not display a worker result completed after a same-metadata rescan',async()=>{
  const oldResult=deferred<string>();
  const currentResult=deferred<string>();
  workers.workerRender.mockReturnValueOnce(oldResult.promise).mockReturnValueOnce(currentResult.promise);

  const before:PreviewModel={id:501,name:'part.stl',format:'stl',available:true,size_bytes:42,modified_at:'unchanged',location_id:9,thumbnail_revision:3};
  const after:PreviewModel={...before,thumbnail_revision:4};
  await act(async()=>root!.render(<Thumbnail model={before}/>));
  await act(async()=>{await vi.advanceTimersByTimeAsync(80)});
  expect(workers.workerRender).toHaveBeenCalledTimes(1);

  await act(async()=>root!.render(<Thumbnail model={after}/>));
  oldResult.resolve('data:image/webp;base64,stale');
  await act(async()=>{await vi.advanceTimersByTimeAsync(160)});
  expect(container.querySelector('img')).toBeNull();
  expect(tauri.invoke).toHaveBeenCalledWith('cache_thumbnail',expect.objectContaining({key:oldKey}));
  expect(workers.workerRender).toHaveBeenCalledTimes(2);

  currentResult.resolve('data:image/webp;base64,current');
  await act(async()=>{await vi.advanceTimersByTimeAsync(160)});
  expect(container.querySelector('img')?.getAttribute('src')).toBe('data:image/webp;base64,current');
 });
});
