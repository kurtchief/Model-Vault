type AiEndpointConfig = { endpoint: string; port: number; remote_consent?: boolean };

export function isRemoteAiEndpoint(config: AiEndpointConfig): boolean {
  const endpoint = config.endpoint.trim() || `http://127.0.0.1:${config.port}`;
  try {
    const url = new URL(endpoint);
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return true;
    const host = url.hostname.toLowerCase().replace(/^\[|\]$/g, '');
    return !(host === 'localhost' || host === '::1' || /^127(?:\.\d{1,3}){3}$/.test(host));
  } catch {
    return true;
  }
}

export function authorizeAiRequest<T extends AiEndpointConfig>(
  config: T,
  dataDescription: string,
  ask: (message: string) => boolean,
  confirmLocal = false,
): { config: (T & { remote_consent: boolean }) | null; message: string } {
  const remote = isRemoteAiEndpoint(config);
  const endpoint = config.endpoint.trim() || `http://127.0.0.1:${config.port}`;
  let host = 'the configured endpoint';
  let secureRemote = false;
  try {
    const url = new URL(endpoint);
    host = url.host || host;
    secureRemote = url.protocol === 'https:';
  } catch {
    // The backend will reject malformed endpoint URLs.
  }
  if (remote && !secureRemote) {
    return { config: null, message: 'Remote AI endpoints must use HTTPS.' };
  }
  if ((remote || confirmLocal) && !ask(`Send ${dataDescription} to ${host}? Remote provider use may incur costs. Continue?`)) {
    return { config: null, message: 'AI request cancelled.' };
  }
  return { config: { ...config, remote_consent: remote }, message: '' };
}
