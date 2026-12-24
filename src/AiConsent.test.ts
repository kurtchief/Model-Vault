import { describe, expect, it, vi } from 'vitest';
import { authorizeAiRequest, isRemoteAiEndpoint } from './AiConsent';

describe('AI endpoint consent', () => {
  it('treats the default and loopback endpoints as local', () => {
    expect(isRemoteAiEndpoint({ endpoint: '', port: 11434 })).toBe(false);
    expect(isRemoteAiEndpoint({ endpoint: 'http://localhost:11434', port: 1 })).toBe(false);
    expect(isRemoteAiEndpoint({ endpoint: 'http://127.0.0.22:11434', port: 1 })).toBe(false);
    expect(isRemoteAiEndpoint({ endpoint: 'http://[::1]:11434', port: 1 })).toBe(false);
  });

  it('requires consent for non-loopback endpoints and treats malformed URLs as remote', () => {
    expect(isRemoteAiEndpoint({ endpoint: 'https://ai.example.org', port: 1 })).toBe(true);
    expect(isRemoteAiEndpoint({ endpoint: 'not a URL', port: 1 })).toBe(true);
  });

  it('requires HTTPS before asking to authorize a remote request', () => {
    const ask = vi.fn(() => true);
    const result = authorizeAiRequest(
      { endpoint: 'http://ai.example.org', port: 1 }, 'catalog metadata', ask,
    );
    expect(result.config).toBeNull();
    expect(result.message).toContain('HTTPS');
    expect(ask).not.toHaveBeenCalled();
  });

  it('passes remote consent only after confirming the data and destination', () => {
    const ask = vi.fn(() => true);
    const config = { endpoint: 'https://ai.example.org/v1', port: 1, token: 'session-only' };
    const result = authorizeAiRequest(config, 'the search text', ask);
    expect(ask).toHaveBeenCalledWith(expect.stringContaining('the search text to ai.example.org'));
    expect(result.config).toEqual({ ...config, remote_consent: true });
  });

  it('cancels remote requests when the user declines', () => {
    const result = authorizeAiRequest(
      { endpoint: 'https://ai.example.org', port: 1 }, 'catalog metadata', () => false,
    );
    expect(result.config).toBeNull();
    expect(result.message).toBe('AI request cancelled.');
  });

  it('keeps remote consent false for local requests and retains optional local confirmation', () => {
    const ask = vi.fn(() => true);
    const result = authorizeAiRequest(
      { endpoint: '', port: 11434 }, 'catalog metadata', ask, true,
    );
    expect(ask).toHaveBeenCalledOnce();
    expect(result.config?.remote_consent).toBe(false);
  });
});
