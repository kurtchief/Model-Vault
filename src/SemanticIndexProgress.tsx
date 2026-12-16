export type SemanticIndexProgress = {
  running: boolean;
  processed: number;
  total: number;
  indexed: number;
  skipped: number;
  cancelled: boolean;
  cancellationRequested: boolean;
};

export function semanticIndexProgressLabel(progress: SemanticIndexProgress): string {
  if (progress.running) {
    const cancellation = progress.cancellationRequested ? ' Cancellation requested.' : '';
    return `Processed ${progress.processed} of ${progress.total} models. Indexed ${progress.indexed}, unchanged or deferred ${progress.skipped}.${cancellation}`;
  }
  if (progress.cancelled) {
    return `Indexing cancelled after ${progress.processed} of ${progress.total} models. Indexed ${progress.indexed}, unchanged or deferred ${progress.skipped}.`;
  }
  if (progress.total > 0 || progress.processed > 0) {
    return `Indexing finished for ${progress.processed} of ${progress.total} models. Indexed ${progress.indexed}, unchanged or deferred ${progress.skipped}.`;
  }
  return 'Semantic index has not been built in this session.';
}

export function SemanticIndexProgressView({
  progress,
}: {
  progress: SemanticIndexProgress | null;
}) {
  if (!progress) return null;
  const maximum = Math.max(progress.total, 1);
  const value = Math.min(progress.processed, maximum);
  return (
    <section aria-label="Semantic index status">
      <progress aria-label="Semantic index progress" value={value} max={maximum} />
      <p role="status">{semanticIndexProgressLabel(progress)}</p>
    </section>
  );
}
