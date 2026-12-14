import {describe,it,expect,vi} from 'vitest';
import {startGeometryWorker} from './GeometryAnalysisClient';

function fakeWorker(){
 return {
  onmessage:null,
  onerror:null,
  onmessageerror:null,
  postMessage:vi.fn(),
  terminate:vi.fn(),
 } as unknown as Worker;
}

describe('geometry worker lifecycle',()=>{
 it('terminates an active worker immediately when cancelled',async()=>{
  const worker=fakeWorker();
  const task=startGeometryWorker(worker,new ArrayBuffer(8),'stl');
  task.cancel(Error('user cancelled'));
  await expect(task.result).rejects.toThrow('user cancelled');
  expect(worker.terminate).toHaveBeenCalledTimes(1);
  expect(worker.onmessage).toBeNull();
  expect(worker.onerror).toBeNull();
  expect(worker.onmessageerror).toBeNull();
 });

 it('terminates a worker when its analysis deadline expires',async()=>{
  vi.useFakeTimers();
  try{
   const worker=fakeWorker();
   const task=startGeometryWorker(worker,new ArrayBuffer(8),'stl',25);
   const rejected=expect(task.result).rejects.toThrow('Geometry analysis timed out');
   await vi.advanceTimersByTimeAsync(25);
   await rejected;
   expect(worker.terminate).toHaveBeenCalledTimes(1);
  }finally{vi.useRealTimers()}
 });

 it('rejects unreadable worker messages and cleans up the worker',async()=>{
  const worker=fakeWorker();
  const task=startGeometryWorker(worker,new ArrayBuffer(8),'stl');
  const handler=worker.onmessageerror;
  expect(handler).not.toBeNull();
  handler?.call(worker,{} as MessageEvent);
  await expect(task.result).rejects.toThrow('Geometry worker returned an unreadable result');
  expect(worker.terminate).toHaveBeenCalledTimes(1);
 });

 it('preserves the exact source hash when model parsing fails',async()=>{
  const worker=fakeWorker();
  const task=startGeometryWorker(worker,new ArrayBuffer(8),'stl');
  const rejected=expect(task.result).rejects.toMatchObject({message:'invalid mesh',sourceSha256:'a'.repeat(64)});
  worker.onmessage?.call(worker,{data:{error:'invalid mesh',sourceSha256:'a'.repeat(64)}} as MessageEvent);
  await rejected;
  expect(worker.terminate).toHaveBeenCalledTimes(1);
 });
});
