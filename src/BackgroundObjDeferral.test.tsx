// @vitest-environment jsdom
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { DeferredObjThumbnailError } from './ObjMaterials';

const mocks = vi.hoisted(() => ({ invoke: vi.fn(), thumbnail: vi.fn() }));
vi.mock('@tauri-apps/api/core', () => ({ invoke: mocks.invoke }));
vi.mock('./Preview', () => ({ thumbnail: mocks.thumbnail }));
vi.mock('./ArchivePreview', () => ({ previewMembers: vi.fn(() => []) }));
vi.mock('./AnalysisActivity', () => ({ geometryActive: () => false }));

import { BackgroundThumbnailSettings } from './BackgroundThumbnails';

describe('OBJ background thumbnail deferral', () => {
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
    vi.useRealTimers();
    localStorage.removeItem('modelvault.backgroundThumbnails');
    localStorage.removeItem('modelvault.archiveThumbnails');
    localStorage.removeItem('modelvault.thumbnailPace');
  });

  it('defers an OBJ with MTL references without recording a failed attempt', async () => {
    vi.useFakeTimers();
    (globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
    localStorage.setItem('modelvault.thumbnailPace', 'fast');
    const candidate = {
      id: 9,
      location_id: 12,
      name: 'part.obj',
      format: 'obj',
      available: true,
      size_bytes: 128,
      modified_at: 'unchanged',
      cache_key: 'obj-content-key',
    };
    let candidateRead = false;
    mocks.invoke.mockImplementation(async (command: string) => {
      if (command === 'thumbnail_failures') return [];
      if (command === 'scan_jobs') return [];
      if (command === 'background_paused') return false;
      if (command === 'thumbnail_cache_stats') return [0, 128, 100];
      if (command === 'thumbnail_candidates') {
        if (!candidateRead) {
          candidateRead = true;
          return [candidate];
        }
        return [];
      }
      if (command === 'cached_thumbnail') return null;
      throw Error(`Unexpected IPC command ${command}`);
    });
    mocks.thumbnail.mockRejectedValue(new DeferredObjThumbnailError());

    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);
    await act(async () => root!.render(<BackgroundThumbnailSettings />));
    const checkbox = container.querySelector<HTMLInputElement>('input[type="checkbox"]');
    expect(checkbox).not.toBeNull();
    await act(async () => {
      checkbox!.click();
      await vi.advanceTimersByTimeAsync(600);
    });

    expect(mocks.thumbnail).toHaveBeenCalledTimes(1);
    expect(mocks.invoke).not.toHaveBeenCalledWith('cache_thumbnail', expect.anything());
    expect(mocks.invoke).not.toHaveBeenCalledWith('record_thumbnail_result', expect.objectContaining({ error: expect.any(String) }));
    expect(container.textContent).toContain('OBJ files with MTL references');
    expect(container.textContent).toContain('0 processed this session · 0 failed attempts');

    await act(async () => {
      checkbox!.click();
      await Promise.resolve();
    });
  });
});
