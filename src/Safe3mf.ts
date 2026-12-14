import {unzipSync} from 'fflate';

const maxExpandedBytes=128*1024*1024;
const maxEntries=4096;

// The ThreeMFLoader expands the package itself. Inspect ZIP metadata first so
// malformed or highly-compressed packages cannot expand without a bound in the
// background analysis worker.
export function validate3mfArchive(raw:ArrayBuffer,expandedLimit=maxExpandedBytes,entryLimit=maxEntries):void{
 let entries=0,expanded=0;
 unzipSync(new Uint8Array(raw),{filter:file=>{
  entries++;
  if(entries>entryLimit)throw Error('3MF archive entry limit exceeded');
  if(!Number.isSafeInteger(file.originalSize)||file.originalSize<0)throw Error('Invalid 3MF entry size');
  expanded+=file.originalSize;
  if(expanded>expandedLimit)throw Error('3MF expanded size limit exceeded');
  return false;
 }});
 if(entries===0)throw Error('Empty 3MF archive');
}
