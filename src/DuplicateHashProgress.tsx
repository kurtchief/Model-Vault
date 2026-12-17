export type DuplicateHashProgress = {
  processed: number;
  total: number;
  hashed: number;
  failed: number;
  cancelled: boolean;
};

export function duplicateHashProgressLabel(progress: DuplicateHashProgress): string {
  return `Processed ${progress.processed.toLocaleString()} of ${progress.total.toLocaleString()} candidates · ${progress.hashed.toLocaleString()} hashes saved · ${progress.failed.toLocaleString()} skipped${progress.cancelled ? ' · cancelled' : ''}`;
}

export function DuplicateHashProgressView({ progress }: { progress: DuplicateHashProgress }) {
  const max = Math.max(1, progress.total);
  const value = Math.min(max, Math.max(0, progress.processed));
  return (
    <div role="status" aria-live="polite">
      <p>{duplicateHashProgressLabel(progress)}</p>
      <progress aria-label="Exact duplicate hashing progress" value={value} max={max} />
    </div>
  );
}
