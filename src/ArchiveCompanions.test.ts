import { beforeEach, describe, expect, it, vi } from 'vitest';
import { invoke } from '@tauri-apps/api/core';
import { readArchiveCompanions } from './ArchiveCompanions';

vi.mock('@tauri-apps/api/core', () => ({ invoke: vi.fn() }));

function response(values: Uint8Array[]) {
  const size = 4 + values.reduce((sum, value) => sum + 4 + value.byteLength, 0);
  const buffer = new ArrayBuffer(size);
  const view = new DataView(buffer);
  view.setUint32(0, values.length, true);
  let offset = 4;
  for (const value of values) {
    view.setUint32(offset, value.byteLength, true);
    offset += 4;
    new Uint8Array(buffer, offset, value.byteLength).set(value);
    offset += value.byteLength;
  }
  return buffer;
}

describe('archive companion response', () => {
  beforeEach(() => vi.clearAllMocks());

  it('reads a deduplicated binary batch and maps payloads to requested paths', async () => {
    vi.mocked(invoke).mockResolvedValue(response([new Uint8Array([1, 2]), new Uint8Array([255, 0, 4])]));
    const model = { id: 7, index: 3, sourceSha256: 'a'.repeat(64) };
    const result = await readArchiveCompanions(model, ['mesh.bin', 'textures/color.png', 'mesh.bin']);
    expect(invoke).toHaveBeenCalledWith('archive_companions', {
      id: 7, index: 3, sourceSha256: 'a'.repeat(64), relatives: ['mesh.bin', 'textures/color.png'],
    });
    expect([...new Uint8Array(result.get('mesh.bin')!)]).toEqual([1, 2]);
    expect([...new Uint8Array(result.get('textures/color.png')!)]).toEqual([255, 0, 4]);
  });

  it('does not call the backend for an empty resource list', async () => {
    expect(await readArchiveCompanions({ id: 7, index: 3, sourceSha256: null }, [])).toEqual(new Map());
    expect(invoke).not.toHaveBeenCalled();
  });

  it('rejects truncated and mismatched binary payloads', async () => {
    vi.mocked(invoke).mockResolvedValue(new ArrayBuffer(4));
    await expect(readArchiveCompanions({ id: 7, index: 3, sourceSha256: null }, ['mesh.bin']))
      .rejects.toThrow('Invalid archive companion response');
    vi.mocked(invoke).mockResolvedValue(response([new Uint8Array([1])]).slice(0, 6));
    await expect(readArchiveCompanions({ id: 7, index: 3, sourceSha256: null }, ['mesh.bin']))
      .rejects.toThrow('Truncated archive companion response');
  });
});
