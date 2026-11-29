import {useEffect,useState} from 'react';
import {invoke} from '@tauri-apps/api/core';
type Settings={hours:number;last:string|null;folder:string};
export function AutoBackup(){const [s,set]=useState<Settings|null>(null);const [error,fail]=useState('');const [busy,setBusy]=useState(false);
 const refresh=()=>invoke<Settings>('auto_backup_settings').then(set).catch(e=>fail(String(e)));
 useEffect(()=>{void refresh()},[]);
 return <section className="panel"><h2>Scheduled catalog backups</h2><p>Back up catalog metadata while ModelVault is running. Original model files are not included.</p><label>Frequency <select disabled={!s||busy} value={s?.hours??0} onChange={e=>{setBusy(true);void invoke('set_auto_backup',{hours:Number(e.target.value)}).then(refresh).catch(e=>fail(String(e))).finally(()=>setBusy(false))}}><option value={0}>Off</option><option value={24}>Daily</option><option value={168}>Weekly</option></select></label>{s&&<><p>Destination: {s.folder}</p><p>Last successful backup: {s.last?s.last+' UTC':'Never'}</p></>}<button onClick={()=>void refresh()}>Refresh status</button><p>Backups are retained until manually removed. Monitor available disk space.</p>{error&&<p role="alert">{error}</p>}</section>}
