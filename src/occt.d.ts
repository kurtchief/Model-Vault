declare module 'occt-import-js' {
 export default function init(options:{locateFile:(name:string)=>string}):Promise<{ReadStepFile:(data:Uint8Array,params:unknown)=>unknown;ReadIgesFile:(data:Uint8Array,params:unknown)=>unknown}>;
}
declare module '*?url' {const url:string;export default url;}
