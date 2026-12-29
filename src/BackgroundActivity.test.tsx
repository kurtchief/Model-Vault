// @vitest-environment jsdom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, describe, expect, it, vi } from 'vitest';

const invokeMock = vi.hoisted(() => vi.fn());
vi.mock('@tauri-apps/api/core', () => ({ invoke: invokeMock }));

import { BackgroundActivity } from './BackgroundActivity';

describe('background activity center', () => {
  let container: HTMLDivElement | undefined;
  let root: Root | undefined;

  afterEach(async () => {
    if (root) {
      await act(async () => root!.unmount());
      root = undefined;
    }
    container?.remove();
    container = undefined;
    vi.clearAllMocks();
  });

  it('shows an older active scan separately from the latest completed history', async () => {
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    invokeMock.mockResolvedValue({
      active_scan_count: 1,
      active_scans: [[1, 'Long-running library', 'running', 'start-time']],
      scans: Array.from({ length: 20 }, (_, index) => [25 - index, 'Recent library', 'completed', 'finish-time']),
      schedules: [],
      events: [],
      thumbnail_failures: 0,
      last_backup: null,
    });
    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);

    await act(async () => {
      root!.render(<BackgroundActivity />);
      await Promise.resolve();
    });

    const details = container.querySelectorAll('details');
    expect(container.textContent).toContain('Active scans1');
    expect(details[1].textContent).toContain('Active scans (showing 1 of 1)');
    expect(details[1].textContent).toContain('#1 · Long-running library · running');
    expect(details[2].textContent).toContain('#25 · Recent library · completed');
    expect(details[2].textContent).toContain('#6 · Recent library · completed');
    expect(details[2].textContent).not.toContain('Long-running library');
    expect(invokeMock).toHaveBeenCalledWith('background_activity');
  });
});
