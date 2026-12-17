import { open, confirm } from '@tauri-apps/plugin-dialog';
import { useEffect, useState } from 'react';
import { invoke } from '@tauri-apps/api/core';

type Project = { id: number; name: string };
type Item = { asset_id: number; name: string; source_path: string | null; destination_path: string | null; status: string; detail: string };
type Plan = { destination_root: string; project: string | null; items: Item[]; ready: number; blocked: number };
type CopyItem = { asset_id: number; source_path: string; destination_path: string; source_sha256: string; status: string; error: string | null; undo_recovery_path: string | null; undo_phase: string | null };
type Journal = { id: number; destination_root: string; project: string | null; status: string; items: CopyItem[] };

export function FileOrganizationPlanner({ ids, onClose }: { ids: number[]; onClose: () => void }) {
  const [root, setRoot] = useState('');
  const [projects, setProjects] = useState<Project[]>([]);
  const [project, setProject] = useState('');
  const [filenameRule, setFilenameRule] = useState('original');
  const [folderRule, setFolderRule] = useState('flat');
  const [plan, setPlan] = useState<Plan | null>(null);
  const [journal, setJournal] = useState<Journal | null>(null);
  const [history, setHistory] = useState<Journal[]>([]);
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [copying, setCopying] = useState(false);
  const [message, setMessage] = useState('');
  const refresh = () => invoke<Journal[]>('file_copy_journal').then(setHistory).catch(e => setMessage(String(e)));
  useEffect(() => {
    void invoke<Project[]>('list_model_sets').then(setProjects).catch(e => setMessage(String(e)));
    void refresh();
  }, []);
  useEffect(() => { setPlan(null); setJournal(null); setApproved(false); }, [ids.join(',')]);
  const clear = () => { setPlan(null); setJournal(null); setApproved(false); };
  const chooseRoot = async () => {
    try {
      const path = await open({ directory: true, multiple: false });
      if (typeof path === 'string') { setRoot(path); clear(); }
    } catch (e) { setMessage(String(e)); }
  };
  const run = async (action: () => Promise<void>) => {
    setBusy(true); setMessage('');
    try { await action(); } catch (e) { setMessage(String(e)); }
    finally { setBusy(false); }
  };
  const preview = () => run(async () => {
    clear();
    setPlan(await invoke<Plan>('preview_file_organization', { ids, destinationRoot: root, projectId: Number(project) || null, rules: { filename: filenameRule, folder: folderRule } }));
    setMessage('Read-only preview ready.');
  });
  const prepare = () => run(async () => {
    setJournal(await invoke<Journal>('prepare_file_copies', { ids, destinationRoot: root, projectId: Number(project) || null, rules: { filename: filenameRule, folder: folderRule } }));
    setApproved(false); await refresh();
    setMessage('Review the prepared paths and content hashes before approving.');
  });
  const execute = () => run(async () => {
    if (!journal || !approved) return;
    setCopying(true);
    let result: Journal;
    try { result = await invoke<Journal>('execute_file_copies', { planId: journal.id, approved: true }); }
    finally { setCopying(false); }
    setJournal(result); setApproved(false); await refresh();
    setMessage(result.status === 'complete' ? 'Verified copies completed. Scan the destination source to include them in the library.' : 'Some items need review. Originals were preserved.');
  });
  const recover = (item: CopyItem) => run(async () => {
    if (!journal || !await confirm('Verify this existing output and link it to the original model? The output must match the reviewed hash.', { title: 'Review interrupted copy', kind: 'warning' })) return;
    setJournal(await invoke<Journal>('review_file_copy', { planId: journal.id, assetId: item.asset_id, approved: true }));
    await refresh();
  });
  const undo = (item: CopyItem) => run(async () => {
    if (!journal || !await confirm('Remove this verified copy? The original must still exist and match the reviewed hash.', { title: 'Undo copy', kind: 'warning' })) return;
    setJournal(await invoke<Journal>('undo_file_copy', { planId: journal.id, assetId: item.asset_id, approved: true }));
    await refresh();
  });
  return <section className="panel">
    <h3>File organization</h3>
    <p>Copies preserve original files. Existing destinations are never overwritten.</p>
    <div className="view-angles">
      <label>Existing destination folder <input aria-label="Destination folder" value={root} onChange={e => { setRoot(e.target.value); clear(); }} /></label>
      <button className="secondary" disabled={busy} onClick={() => void chooseRoot()}>Choose folder…</button>
      <label>Project filter <select value={project} onChange={e => { setProject(e.target.value); if (!e.target.value && folderRule === 'project') setFolderRule('flat'); clear(); }}>
        <option value="">All selected models</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
      </select></label>
      <label>Folder rule <select value={folderRule} onChange={e => { setFolderRule(e.target.value); clear(); }}>
        <option value="flat">Flat folder</option><option value="format">By format</option><option value="project" disabled={!project}>By project</option>
      </select></label>
      <label>Filename rule <select value={filenameRule} onChange={e => { setFilenameRule(e.target.value); clear(); }}>
        <option value="original">Original name</option><option value="id_original">Model ID and name</option><option value="id">Model ID</option>
      </select></label>
      <button disabled={busy || !root.trim() || !ids.length || ids.length > 100} onClick={() => void preview()}>Preview {ids.length} selected</button>
      <button className="secondary" disabled={busy} onClick={onClose}>Close plan</button>
    </div>
    <p role="status">{message}</p>
    {copying && <button className="secondary" onClick={() => void invoke('cancel_file_copies').catch(e => setMessage(String(e)))}>Cancel copy</button>}
    {plan && <>
      <p>{plan.ready} ready · {plan.blocked} need review · {plan.destination_root}</p>
      <div className="model-list">{plan.items.map(item => <article className="source" key={item.asset_id}>
        <div><strong>{item.name}</strong><small>{item.status} · {item.detail}</small>
          <small>{item.source_path}</small><small>{item.destination_path}</small></div>
      </article>)}</div>
      {!journal && <button disabled={busy || !plan.ready} onClick={() => void prepare()}>Prepare copy review</button>}
    </>}
    <label>Saved copy journals <select value={journal?.id ?? ''} disabled={busy} onChange={e => {
      setJournal(history.find(j => j.id === Number(e.target.value)) ?? null); setApproved(false);
    }}><option value="">Select a journal</option>{history.map(j => <option key={j.id} value={j.id}>#{j.id} · {j.status}</option>)}</select></label>
    {journal && <section>
      <h4>Copy journal #{journal.id} · {journal.status}</h4>
      <div className="model-list">{journal.items.map(item => <article className="source" key={item.asset_id}>
        <div><strong>Model #{item.asset_id} · {item.status}</strong>
          <small>{item.source_path}</small><small>→ {item.destination_path}</small>
          <small>SHA-256 {item.source_sha256}</small>{item.error && <small>{item.error}</small>}
          {item.undo_recovery_path && <small>Undo recovery file: {item.undo_recovery_path}</small>}</div>
        {['review', 'copying'].includes(item.status) && <button disabled={busy} onClick={() => void recover(item)}>Review existing output</button>}
        {['complete', 'undoing'].includes(item.status) && <button disabled={busy} onClick={() => void undo(item)}>Undo copy</button>}
      </article>)}</div>
      {['prepared', 'running', 'review'].includes(journal.status) && <>
        <label><input type="checkbox" checked={approved} disabled={busy} onChange={e => setApproved(e.target.checked)} /> I approve copying the listed pending files to these destinations</label>
        <button disabled={busy || !approved} onClick={() => void execute()}>Copy approved files</button>
      </>}
    </section>}
  </section>;
}
