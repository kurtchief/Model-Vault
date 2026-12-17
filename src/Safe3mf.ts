import {unzipSync} from 'fflate';

const maxExpandedBytes=128*1024*1024;
const maxSourceBytes=64*1024*1024;
const maxEntries=4096;

// ThreeMFLoader expands the package itself. Inspect ZIP metadata first so
// malformed or highly-compressed packages cannot expand without a bound in any
// preview or analysis path.
export function validate3mfArchive(raw:ArrayBuffer,expandedLimit=maxExpandedBytes,entryLimit=maxEntries):void{
 if(raw.byteLength===0||raw.byteLength>maxSourceBytes)throw Error('3MF source size limit exceeded');
 let entries=0,expanded=0,hasRelationships=false,hasModel=false;
 unzipSync(new Uint8Array(raw),{filter:file=>{
  entries++;
  if(entries>entryLimit)throw Error('3MF archive entry limit exceeded');
  if(!Number.isSafeInteger(file.originalSize)||file.originalSize<0)throw Error('Invalid 3MF entry size');
  expanded+=file.originalSize;
  if(expanded>expandedLimit)throw Error('3MF expanded size limit exceeded');
  hasRelationships ||= /_rels\/.rels$/i.test(file.name);
  hasModel ||= /^3D\/.*\.model$/i.test(file.name);
  return false;
 }});
 if(entries===0)throw Error('Empty 3MF archive');
 if(!hasRelationships||!hasModel)throw Error('3MF archive is missing its model or relationship part');
}
