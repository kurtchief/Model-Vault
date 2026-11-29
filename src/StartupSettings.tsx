import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
type Startup={enabled:boolean;hidden:boolean};
export function StartupSettings(){const [s,set]=useState<Startup|null>(null);const [busy,setBusy]=useState(false);const [error,fail]=useState('');
 const refresh=()=>invoke<Startup>('startup_settings').then(set).catch(e=>fail(String(e)));
 useEffect(()=>{void refresh()},[]);
 const save=(enabled:boolean,hidden:boolean)=>{setBusy(true);fail('');void invoke('set_startup',{enabled,startHidden:hidden}).catch(e=>fail(String(e))).then(refresh).finally(()=>setBusy(false))};
 return <div><h3>Windows startup</h3><label><input type="checkbox" checked={s?.enabled??false} disabled={!s||busy} onChange={e=>save(e.target.checked,s?.hidden??false)}/> Start ModelVault when I sign into Windows</label><label><input type="checkbox" checked={s?.hidden??false} disabled={!s?.enabled||busy} onChange={e=>save(true,e.target.checked)}/> Start in the system tray</label><p>Normal manual launches still open the main window. Background operation requires a signed-in user.</p>{error&&<p role="alert">{error}</p>}</div>}
