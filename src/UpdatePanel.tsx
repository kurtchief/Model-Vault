import {useEffect,useState} from 'react';import {invoke} from '@tauri-apps/api/core';
type Update={version:string;notes:string|null};
let startup:Promise<Update|null>|undefined;
export function UpdatePanel({desktop,compact=false}:{desktop:boolean;compact?:boolean}){const [update,setUpdate]=useState<Update|null>(null);const [status,setStatus]=useState('');const [busy,setBusy]=useState(false);
useEffect(()=>{if(!desktop)return;let live=true;startup??=invoke<Update|null>('check_update');void startup.then(u=>{if(live)setUpdate(u)}).catch(()=>{});return()=>{live=false}},[desktop]);
const check=async()=>{setBusy(true);try{const u=await invoke<Update|null>('check_update');setUpdate(u);setStatus(u?'Update available':'You are up to date')}catch(e){setStatus(String(e))}finally{setBusy(false)}};
const install=async()=>{if(!update||!confirm('Back up the catalog and install version '+update.version+'? Save your work first. ModelVault will restart.'))return;setBusy(true);try{await invoke('install_update',{version:update.version})}catch(e){setStatus(String(e))}finally{setBusy(false)}};
if(compact&&!update)return null;return <div><button disabled={!desktop||busy} onClick={()=>void check()}>Check for updates</button>{update&&<div><p>Version {update.version} available</p><p>{update.notes}</p><button disabled={busy} onClick={()=>void install()}>Back up and install</button></div>}{status&&<p role="status">{status}</p>}{busy&&<p>Working…</p>}</div>}
