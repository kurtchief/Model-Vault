import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
export function BackgroundSettings(){
 const [value,setValue]=useState<boolean|null>(null);const [busy,setBusy]=useState(false);const [error,setError]=useState('');
 useEffect(()=>{void invoke<boolean>('close_to_tray').then(setValue).catch(e=>setError(String(e)))},[]);
 return <section className="panel"><h2>Startup and background processing</h2><label><input type="checkbox" checked={value===true} disabled={value===null||busy} onChange={e=>{const next=e.target.checked;setBusy(true);setError('');void invoke('set_close_to_tray',{value:next}).then(()=>setValue(next)).catch(e=>setError(String(e))).finally(()=>setBusy(false))}}/> Continue running in the system tray when closing the window</label><p>Scheduled scans, backups and enabled thumbnail processing can continue while the window is hidden. Use the tray icon to reopen ModelVault or choose Exit ModelVault to stop processing completely.</p>{error&&<p role="alert">{error}</p>}</section>
}
