import { useEffect, useState } from 'react';
import { invoke } from '@tauri-apps/api/core';

type ScanRow = [number, string, string, string];
type Activity = {
  active_scan_count: number;
  active_scans: ScanRow[];
  scans: ScanRow[];
  schedules: [string, number, number][];
  events: [string, string, string][];
  thumbnail_failures: number;
  last_backup: string | null;
};

export function BackgroundActivity() {
  const [data, setData] = useState<Activity | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let live = true;
    let busy = false;
    const refresh = async () => {
      if (busy) return;
      busy = true;
      try {
        const activity = await invoke<Activity>('background_activity');
        if (live) {
          setData(activity);
          setError('');
        }
      } catch (e) {
        if (live) setError(String(e));
      } finally {
        busy = false;
      }
    };
    void refresh();
    const timer = setInterval(() => void refresh(), 5000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, []);

  const shownActiveScans = data?.active_scans.length ?? 0;
  const totalActiveScans = data?.active_scan_count ?? 0;

  return (
    <section className="panel">
      <h2>Background activity</h2>
      {error && <p role="alert">{error}</p>}
      {data ? (
        <>
          <div className="stats">
            <div className="stat"><span>Scheduled sources</span><strong>{data.schedules.length}</strong></div>
            <div className="stat"><span>Active scans</span><strong>{totalActiveScans}</strong></div>
            <div className="stat"><span>Thumbnail failures</span><strong>{data.thumbnail_failures}</strong></div>
          </div>
          <p>Last successful scheduled backup: {data.last_backup ? `${data.last_backup} UTC` : 'Never'}</p>
          <details>
            <summary>Upcoming scans (up to 100)</summary>
            {data.schedules.map(([path, minutes, next]) => (
              <p key={path}>{path} · every {minutes} min · {new Date(next * 1000).toLocaleString()}</p>
            ))}
          </details>
          <details>
            <summary>Active scans (showing {shownActiveScans} of {totalActiveScans})</summary>
            {data.active_scans.map(([id, path, status, created]) => (
              <p key={id}>#{id} · {path} · {status} · {created} UTC</p>
            ))}
            {totalActiveScans > shownActiveScans && (
              <p>{(totalActiveScans - shownActiveScans).toLocaleString()} additional active scans are not shown.</p>
            )}
            {totalActiveScans === 0 && <p>No active scans.</p>}
          </details>
          <details>
            <summary>Recent scans (up to 20)</summary>
            {data.scans.map(([id, path, status, created]) => (
              <p key={id}>#{id} · {path} · {status} · {created} UTC</p>
            ))}
          </details>
          <details>
            <summary>Recent diagnostic events</summary>
            {data.events.map(([at, level, message], index) => (
              <p key={index}>{at} UTC · {level} · {message}</p>
            ))}
          </details>
        </>
      ) : (
        <p>Loading activity…</p>
      )}
    </section>
  );
}
