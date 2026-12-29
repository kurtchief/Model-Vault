import { describe, expect, it } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import {
  SemanticIndexProgressView,
  semanticIndexProgressLabel,
  type SemanticIndexProgress,
} from './SemanticIndexProgress';

describe('semantic index progress', () => {
  const progress: SemanticIndexProgress = {
    running: true,
    processed: 3,
    total: 10,
    indexed: 2,
    skipped: 1,
    cancelled: false,
    cancellationRequested: true,
  };

  it('reports indexed work and pending cancellation', () => {
    expect(semanticIndexProgressLabel(progress)).toContain('Processed 3 of 10 models');
    expect(semanticIndexProgressLabel(progress)).toContain('Cancellation requested');
  });

  it('renders an accessible progress indicator with bounded values', () => {
    const html = renderToStaticMarkup(<SemanticIndexProgressView progress={progress} />);
    expect(html).toContain('aria-label="Semantic index progress"');
    expect(html).toContain('value="3" max="10"');
    expect(html).toContain('role="status"');
  });

  it('clamps progress if the catalog grows after indexing starts', () => {
    const html = renderToStaticMarkup(
      <SemanticIndexProgressView progress={{ ...progress, processed: 14, total: 10 }} />,
    );
    expect(html).toContain('value="10" max="10"');
  });
});
