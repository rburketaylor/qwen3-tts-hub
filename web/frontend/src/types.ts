export interface HealthResponse {
  ok: boolean;
  project_root: string;
  venv_present: boolean;
  sox_present: boolean;
}

export interface ProbeResponse {
  ok: boolean;
  stdout: string;
  parsed: Record<string, string>;
}

export interface SpeakersResponse {
  ok: boolean;
  speakers: string[];
  stdout: string;
}

export interface DownloadResponse {
  ok: boolean;
  stdout: string;
}

export interface GenerateResponse {
  ok: boolean;
  output_path?: string;
  metrics: Record<string, number>;
  stdout: string;
}

export interface BenchmarkResponse {
  ok: boolean;
  summary: Record<string, number | string>;
  stdout: string;
}

export interface OutputFile {
  name: string;
  path: string;
  size_bytes: number;
  modified_epoch: number;
  url: string;
}

export interface OutputsResponse {
  ok: boolean;
  files: OutputFile[];
}

export type RequestStatus = 'idle' | 'loading' | 'success' | 'error';

export interface CustomRequest {
  model?: string;
  text: string;
  language?: string;
  speaker?: string;
  instruct?: string;
  dtype?: string;
  device?: string;
  attn_implementation?: string;
  max_new_tokens?: number;
  output?: string;
}

export interface DesignRequest {
  model?: string;
  text: string;
  language?: string;
  instruct: string;
  dtype?: string;
  device?: string;
  attn_implementation?: string;
  max_new_tokens?: number;
  output?: string;
}

export interface CloneRequest {
  text: string;
  reference_audio_file: File;
  model?: string;
  reference_text?: string;
  language?: string;
  dtype?: string;
  device?: string;
  attn_implementation?: string;
  max_new_tokens?: number;
  output?: string;
}

export interface BenchmarkRequest {
  text: string;
  model?: string;
  speaker?: string;
  language?: string;
  instruct?: string;
  runs?: number;
  warmup?: number;
  dtype?: string;
  device?: string;
  attn_implementation?: string;
  max_new_tokens?: number;
}
