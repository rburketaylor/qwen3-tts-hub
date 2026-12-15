import type {
  HealthResponse,
  ProbeResponse,
  SpeakersResponse,
  DownloadResponse,
  GenerateResponse,
  BenchmarkResponse,
  OutputsResponse,
} from './types';

const API_BASE = 'http://localhost:8001/api';

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: {
      ...options?.headers,
    },
  });
  if (!response.ok) {
    const error = await response.text();
    throw new Error(error || `HTTP ${response.status}`);
  }
  return response.json();
}

export async function getHealth(): Promise<HealthResponse> {
  return fetchJson(`${API_BASE}/health`);
}

export async function postProbe(): Promise<ProbeResponse> {
  return fetchJson(`${API_BASE}/probe`, {
    method: 'POST',
  });
}

export async function postSpeakers(model?: string): Promise<SpeakersResponse> {
  return fetchJson(`${API_BASE}/speakers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model }),
  });
}

export async function postDownload(
  model: string,
  localDir?: string,
  revision?: string,
  allowPattern?: string[]
): Promise<DownloadResponse> {
  return fetchJson(`${API_BASE}/download`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      model,
      local_dir: localDir,
      revision,
      allow_pattern: allowPattern,
    }),
  });
}

export async function postGenerateCustom(req: Record<string, unknown>): Promise<GenerateResponse> {
  return fetchJson(`${API_BASE}/generate/custom`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
}

export async function postGenerateDesign(req: Record<string, unknown>): Promise<GenerateResponse> {
  return fetchJson(`${API_BASE}/generate/design`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
}

export async function postGenerateClone(formData: FormData): Promise<GenerateResponse> {
  return fetchJson(`${API_BASE}/generate/clone`, {
    method: 'POST',
    body: formData,
  });
}

export async function postBenchmark(req: Record<string, unknown>): Promise<BenchmarkResponse> {
  return fetchJson(`${API_BASE}/benchmark`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(req),
  });
}

export async function getOutputs(): Promise<OutputsResponse> {
  return fetchJson(`${API_BASE}/outputs`);
}
