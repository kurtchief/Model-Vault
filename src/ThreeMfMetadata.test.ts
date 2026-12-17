// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { invoke } from '@tauri-apps/api/core';
import { zipSync } from 'fflate';
import { packageMetadata } from './Formats';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));

const bytes = (text: string) => new TextEncoder().encode(text);
const archive = (model: Uint8Array, extra: Record<string, Uint8Array> = {}) => {
  const packed = zipSync({
    '_rels/.rels': bytes('<Relationships/>'),
    '3D/3dmodel.model': model,
    ...extra,
  });
  return packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
};

describe('3MF package metadata limits', () => {
  beforeEach(() => vi.clearAllMocks());

  it('validates package bounds before parsing metadata', async () => {
    const malformed = zipSync({ '3D/3dmodel.model': bytes('<model unit="millimeter"/>') });
    vi.mocked(invoke).mockResolvedValue(malformed.buffer.slice(malformed.byteOffset, malformed.byteOffset + malformed.byteLength) as ArrayBuffer);
    await expect(packageMetadata(7, 11)).rejects.toThrow('3MF archive is missing its model or relationship part');
    expect(invoke).toHaveBeenCalledWith('model_bytes', { id: 7, locationId: 11 });
  });

  it('expands only the canonical model metadata part', async () => {
    vi.mocked(invoke).mockResolvedValue(archive(
      bytes('<model unit="millimeter"><build><item objectid="1"/></build></model>'),
      { '3D/other.model': bytes('<model unit="inch"/>') },
    ));

    await expect(packageMetadata(7, 11)).resolves.toContain('Unit: millimeter');
    await expect(packageMetadata(7, 11)).resolves.not.toContain('Unit: inch');
  });

  it('rejects oversized canonical metadata before expanding the member', async () => {
    vi.mocked(invoke).mockResolvedValue(archive(new Uint8Array(8 * 1024 * 1024 + 1)));
    await expect(packageMetadata(7, 11)).rejects.toThrow('3MF metadata size limit exceeded');
  });
});
