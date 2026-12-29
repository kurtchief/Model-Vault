import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import {
  DuplicateHashProgressView,
  duplicateHashProgressLabel,
  type DuplicateHashProgress,
} from './DuplicateHashProgress';

describe('exact duplicate hashing progress', () => {
  const progress: DuplicateHashProgress = {
    processed: 3,
    total: 10,
    hashed: 2,
    failed: 1,
    cancelled: false,
    complete: false,
  };

  it('reports candidate, saved-hash, and skipped counts', () => {
    expect(duplicateHashProgressLabel(progress)).toContain('Processed 3 of 10 candidates counted at start');
    expect(duplicateHashProgressLabel(progress)).toContain('2 hashes saved');
    expect(duplicateHashProgressLabel(progress)).toContain('1 skipped');
  });

  it('renders an accessible bounded progress indicator', () => {
    const html = renderToStaticMarkup(<DuplicateHashProgressView progress={progress} />);
    expect(html).toContain('aria-label="Exact duplicate hashing progress"');
    expect(html).toContain('value="3" max="10"');
    expect(html).toContain('role="status"');
  });

  it('marks cancellation and clamps progress to the candidate total', () => {
    expect(duplicateHashProgressLabel({ ...progress, cancelled: true, complete: true })).toContain('cancelled');
    expect(duplicateHashProgressLabel({ ...progress, complete: true })).toContain('complete');
    const html = renderToStaticMarkup(
      <DuplicateHashProgressView progress={{ ...progress, processed: 14 }} />,
    );
    expect(html).toContain('value="10" max="10"');
  });
});
