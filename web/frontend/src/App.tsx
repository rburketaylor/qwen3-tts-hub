import { useState, useEffect } from 'react';
import * as api from './api';
import type { 
  HealthResponse, 
  ProbeResponse, 
  SpeakersResponse,
  GenerateResponse,
  BenchmarkResponse,
  OutputsResponse,
  RequestStatus 
} from './types';

type TabId = 'status' | 'download' | 'speakers' | 'custom' | 'design' | 'clone' | 'benchmark' | 'outputs';

function App() {
  const [activeTab, setActiveTab] = useState<TabId>('status');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthStatus, setHealthStatus] = useState<RequestStatus>('idle');

  useEffect(() => {
    loadHealth();
  }, []);

  const loadHealth = async () => {
    setHealthStatus('loading');
    try {
      const data = await api.getHealth();
      setHealth(data);
      setHealthStatus('success');
    } catch (e) {
      setHealthStatus('error');
    }
  };

  const tabs: { id: TabId; label: string }[] = [
    { id: 'status', label: 'System Status' },
    { id: 'download', label: 'Model Download' },
    { id: 'speakers', label: 'Speakers' },
    { id: 'custom', label: 'Custom Voice' },
    { id: 'design', label: 'Voice Design' },
    { id: 'clone', label: 'Voice Clone' },
    { id: 'benchmark', label: 'Benchmark' },
    { id: 'outputs', label: 'Outputs' },
  ];

  return (
    <div className="container">
      <header>
        <h1>Qwen3-TTS Web UI</h1>
        <p className="subtitle">Local TTS generation without CLI commands</p>
      </header>

      <div className="tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="content">
        {activeTab === 'status' && <StatusTab health={health} healthStatus={healthStatus} onRefresh={loadHealth} />}
        {activeTab === 'download' && <DownloadTab />}
        {activeTab === 'speakers' && <SpeakersTab />}
        {activeTab === 'custom' && <CustomTab />}
        {activeTab === 'design' && <DesignTab />}
        {activeTab === 'clone' && <CloneTab />}
        {activeTab === 'benchmark' && <BenchmarkTab />}
        {activeTab === 'outputs' && <OutputsTab />}
      </div>
    </div>
  );
}

function StatusTab({ health, healthStatus, onRefresh }: { 
  health: HealthResponse | null; 
  healthStatus: RequestStatus;
  onRefresh: () => void;
}) {
  const [probeStatus, setProbeStatus] = useState<RequestStatus>('idle');
  const [probeData, setProbeData] = useState<ProbeResponse | null>(null);

  const runProbe = async () => {
    setProbeStatus('loading');
    try {
      const data = await api.postProbe();
      setProbeData(data);
      setProbeStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setProbeStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>System Status</h2>
      
      <div className="grid-3">
        <div className="metric-card">
          <div className="metric-label">Virtual Environment</div>
          <div className="metric-value">
            {healthStatus === 'loading' ? 'Checking...' : health?.venv_present ? 
              <span className="status-badge success">Present</span> : 
              <span className="status-badge error">Missing</span>}
          </div>
        </div>
        <div className="metric-card">
          <div className="metric-label">SoX Binary</div>
          <div className="metric-value">
            {health?.sox_present ? 
              <span className="status-badge success">Installed</span> : 
              <span className="status-badge warning">Not Found</span>}
          </div>
        </div>
        <div className="metric-card">
          <div className="metric-label">Project Root</div>
          <div className="metric-value" style={{fontSize: '0.85rem'}}>
            {health?.project_root || 'Unknown'}
          </div>
        </div>
      </div>

      <div style={{marginTop: '20px'}}>
        <button onClick={onRefresh}>Refresh Status</button>
      </div>

      <div style={{marginTop: '30px'}}>
        <h2>System Probe</h2>
        <div className="btn-group">
          <button onClick={runProbe} disabled={probeStatus === 'loading'}>
            {probeStatus === 'loading' ? <><span className="loading-spinner"></span>Running...</> : 'Run Probe'}
          </button>
        </div>

        {probeData && (
          <div style={{marginTop: '15px'}}>
            {probeData.ok ? (
              <div className="probe-info">
                {Object.entries(probeData.parsed).map(([key, value]) => (
                  <div key={key} className="probe-item">
                    <strong>{key}:</strong> {value}
                  </div>
                ))}
              </div>
            ) : (
              <div className="error-box">{probeData.stdout}</div>
            )}
            
            {probeData?.stdout && (
              <details style={{marginTop: '15px'}}>
                <summary className="logs-toggle">Raw Output</summary>
                <div className="logs">{probeData.stdout}</div>
              </details>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function DownloadTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [model, setModel] = useState('Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice');
  const [result, setResult] = useState<{ ok: boolean; stdout: string } | null>(null);

  const handleDownload = async () => {
    setStatus('loading');
    setResult(null);
    try {
      const data = await api.postDownload(model);
      setResult(data);
      setStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setResult({ ok: false, stdout: String(e) });
      setStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>Download Model</h2>
      
      <div className="form-group">
        <label>Model ID</label>
        <input 
          value={model} 
          onChange={e => setModel(e.target.value)}
          placeholder="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
        />
      </div>

      <button onClick={handleDownload} disabled={status === 'loading'}>
        {status === 'loading' ? <><span className="loading-spinner"></span>Downloading...</> : 'Download Model'}
      </button>

      {result && (
        <div style={{marginTop: '15px'}}>
          {result.ok ? (
            <div className="success-box">Model downloaded successfully!</div>
          ) : (
            <div className="error-box">{result.stdout}</div>
          )}
        </div>
      )}
    </div>
  );
}

function SpeakersTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [model, setModel] = useState('Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice');
  const [result, setResult] = useState<SpeakersResponse | null>(null);

  const handleList = async () => {
    setStatus('loading');
    setResult(null);
    try {
      const data = await api.postSpeakers(model);
      setResult(data);
      setStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setResult({ ok: false, speakers: [], stdout: String(e) });
      setStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>List Speakers</h2>
      
      <div className="form-group">
        <label>Model ID</label>
        <input 
          value={model} 
          onChange={e => setModel(e.target.value)}
          placeholder="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
        />
      </div>

      <button onClick={handleList} disabled={status === 'loading'}>
        {status === 'loading' ? <><span className="loading-spinner"></span>Loading...</> : 'List Speakers'}
      </button>

      {result && (
        <div style={{marginTop: '15px'}}>
          {result.ok ? (
            <div className="speaker-list">
              {result.speakers.length > 0 ? (
                result.speakers.map(speaker => (
                  <span key={speaker} className="speaker-tag">{speaker}</span>
                ))
              ) : (
                <p>No speakers found</p>
              )}
            </div>
          ) : (
            <div className="error-box">{result.stdout}</div>
          )}
        </div>
      )}
    </div>
  );
}

function CustomTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [text, setText] = useState('');
  const [speaker, setSpeaker] = useState('serena');
  const [language, setLanguage] = useState('English');
  const [model, setModel] = useState('Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice');
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [showLogs, setShowLogs] = useState(false);

  const handleGenerate = async () => {
    if (!text.trim()) return;
    setStatus('loading');
    setResult(null);
    try {
      const data = await api.postGenerateCustom({
        text,
        speaker,
        language,
        model,
      });
      setResult(data);
      setStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setResult({ ok: false, stdout: String(e), metrics: {} });
      setStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>Generate Custom Voice</h2>
      
      <div className="grid-2">
        <div className="form-group">
          <label>Model</label>
          <input value={model} onChange={e => setModel(e.target.value)} />
        </div>
        <div className="form-group">
          <label>Speaker</label>
          <input value={speaker} onChange={e => setSpeaker(e.target.value)} />
        </div>
      </div>

      <div className="form-group">
        <label>Language</label>
        <input value={language} onChange={e => setLanguage(e.target.value)} />
      </div>

      <div className="form-group">
        <label>Text</label>
        <textarea 
          value={text} 
          onChange={e => setText(e.target.value)}
          placeholder="Enter text to synthesize..."
        />
      </div>

      <button onClick={handleGenerate} disabled={status === 'loading' || !text.trim()}>
        {status === 'loading' ? <><span className="loading-spinner"></span>Generating...</> : 'Generate'}
      </button>

      {result && (
        <div style={{marginTop: '15px'}}>
          {result.ok ? (
            <>
              <div className="success-box">Audio generated successfully!</div>
              
              {result.metrics && Object.keys(result.metrics).length > 0 && (
                <div className="metrics">
                  {Object.entries(result.metrics).map(([key, value]) => (
                    <div key={key} className="metric-card">
                      <div className="metric-label">{key}</div>
                      <div className="metric-value">{typeof value === 'number' ? value.toFixed(3) : value}</div>
                    </div>
                  ))}
                </div>
              )}

              {result.output_path && (
                <div style={{marginTop: '15px'}}>
                  <audio controls src={`http://localhost:8001/api/outputs/${encodeURIComponent(result.output_path.split('/').pop() || '')}`}>
                    Your browser does not support audio.
                  </audio>
                </div>
              )}
            </>
          ) : (
            <div className="error-box">{result.stdout}</div>
          )}

          <button className="btn-secondary" style={{marginTop: '10px'}} onClick={() => setShowLogs(!showLogs)}>
            {showLogs ? 'Hide' : 'Show'} Logs
          </button>

          {showLogs && result?.stdout && (
            <div className="logs" style={{marginTop: '10px'}}>{result.stdout}</div>
          )}
        </div>
      )}
    </div>
  );
}

function DesignTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [text, setText] = useState('');
  const [instruct, setInstruct] = useState('');
  const [language, setLanguage] = useState('English');
  const [model, setModel] = useState('Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign');
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [showLogs, setShowLogs] = useState(false);

  const handleGenerate = async () => {
    if (!text.trim() || !instruct.trim()) return;
    setStatus('loading');
    setResult(null);
    try {
      const data = await api.postGenerateDesign({
        text,
        instruct,
        language,
        model,
      });
      setResult(data);
      setStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setResult({ ok: false, stdout: String(e), metrics: {} });
      setStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>Generate Voice Design</h2>
      
      <div className="form-group">
        <label>Model</label>
        <input value={model} onChange={e => setModel(e.target.value)} />
      </div>

      <div className="form-group">
        <label>Language</label>
        <input value={language} onChange={e => setLanguage(e.target.value)} />
      </div>

      <div className="form-group">
        <label>Text</label>
        <textarea 
          value={text} 
          onChange={e => setText(e.target.value)}
          placeholder="Enter text to synthesize..."
        />
      </div>

      <div className="form-group">
        <label>Instruction (describe voice characteristics)</label>
        <textarea 
          value={instruct} 
          onChange={e => setInstruct(e.target.value)}
          placeholder="e.g., A warm, friendly female voice with a slight British accent"
        />
      </div>

      <button onClick={handleGenerate} disabled={status === 'loading' || !text.trim() || !instruct.trim()}>
        {status === 'loading' ? <><span className="loading-spinner"></span>Generating...</> : 'Generate'}
      </button>

      {result && (
        <div style={{marginTop: '15px'}}>
          {result.ok ? (
            <>
              <div className="success-box">Audio generated successfully!</div>
              
              {result.metrics && Object.keys(result.metrics).length > 0 && (
                <div className="metrics">
                  {Object.entries(result.metrics).map(([key, value]) => (
                    <div key={key} className="metric-card">
                      <div className="metric-label">{key}</div>
                      <div className="metric-value">{typeof value === 'number' ? value.toFixed(3) : value}</div>
                    </div>
                  ))}
                </div>
              )}

              {result.output_path && (
                <div style={{marginTop: '15px'}}>
                  <audio controls src={`http://localhost:8001/api/outputs/${encodeURIComponent(result.output_path.split('/').pop() || '')}`}>
                    Your browser does not support audio.
                  </audio>
                </div>
              )}
            </>
          ) : (
            <div className="error-box">{result.stdout}</div>
          )}

          <button className="btn-secondary" style={{marginTop: '10px'}} onClick={() => setShowLogs(!showLogs)}>
            {showLogs ? 'Hide' : 'Show'} Logs
          </button>

          {showLogs && result?.stdout && (
            <div className="logs" style={{marginTop: '10px'}}>{result.stdout}</div>
          )}
        </div>
      )}
    </div>
  );
}

function CloneTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [model, setModel] = useState('Qwen/Qwen3-TTS-12Hz-1.7B-Base');
  const [text, setText] = useState('');
  const [language, setLanguage] = useState('English');
  const [referenceText, setReferenceText] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<GenerateResponse | null>(null);
  const [showLogs, setShowLogs] = useState(false);

  const handleGenerate = async () => {
    if (!text.trim() || !file) return;
    setStatus('loading');
    setResult(null);
    
    const formData = new FormData();
    formData.append('text', text);
    formData.append('model', model);
    formData.append('language', language);
    formData.append('reference_audio_file', file);
    if (referenceText) formData.append('reference_text', referenceText);

    try {
      const data = await api.postGenerateClone(formData);
      setResult(data);
      setStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setResult({ ok: false, stdout: String(e), metrics: {} });
      setStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>Generate Voice Clone</h2>
      
      <div className="form-group">
        <label>Model ID or local path</label>
        <input value={model} onChange={e => setModel(e.target.value)} />
      </div>

      <div className="form-group">
        <label>Reference Audio (wav, mp3, flac, m4a, ogg)</label>
        <input 
          type="file" 
          accept=".wav,.mp3,.flac,.m4a,.ogg"
          onChange={e => setFile(e.target.files?.[0] || null)}
        />
      </div>

      <div className="form-group">
        <label>Language</label>
        <input value={language} onChange={e => setLanguage(e.target.value)} />
      </div>

      <div className="form-group">
        <label>Reference Text (optional - transcription of the audio)</label>
        <textarea 
          value={referenceText} 
          onChange={e => setReferenceText(e.target.value)}
          placeholder="Text spoken in the reference audio..."
        />
      </div>

      <div className="form-group">
        <label>Text to synthesize</label>
        <textarea 
          value={text} 
          onChange={e => setText(e.target.value)}
          placeholder="Enter text to synthesize with cloned voice..."
        />
      </div>

      <button onClick={handleGenerate} disabled={status === 'loading' || !text.trim() || !file}>
        {status === 'loading' ? <><span className="loading-spinner"></span>Generating...</> : 'Generate Clone'}
      </button>

      {result && (
        <div style={{marginTop: '15px'}}>
          {result.ok ? (
            <>
              <div className="success-box">Voice cloned successfully!</div>
              
              {result.metrics && Object.keys(result.metrics).length > 0 && (
                <div className="metrics">
                  {Object.entries(result.metrics).map(([key, value]) => (
                    <div key={key} className="metric-card">
                      <div className="metric-label">{key}</div>
                      <div className="metric-value">{typeof value === 'number' ? value.toFixed(3) : value}</div>
                    </div>
                  ))}
                </div>
              )}

              {result.output_path && (
                <div style={{marginTop: '15px'}}>
                  <audio controls src={`http://localhost:8001/api/outputs/${encodeURIComponent(result.output_path.split('/').pop() || '')}`}>
                    Your browser does not support audio.
                  </audio>
                </div>
              )}
            </>
          ) : (
            <div className="error-box">{result.stdout}</div>
          )}

          <button className="btn-secondary" style={{marginTop: '10px'}} onClick={() => setShowLogs(!showLogs)}>
            {showLogs ? 'Hide' : 'Show'} Logs
          </button>

          {showLogs && result?.stdout && (
            <div className="logs" style={{marginTop: '10px'}}>{result.stdout}</div>
          )}
        </div>
      )}
    </div>
  );
}

function BenchmarkTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [text, setText] = useState('');
  const [speaker, setSpeaker] = useState('serena');
  const [language, setLanguage] = useState('English');
  const [runs, setRuns] = useState(5);
  const [warmup, setWarmup] = useState(1);
  const [result, setResult] = useState<BenchmarkResponse | null>(null);
  const [showLogs, setShowLogs] = useState(false);

  const handleRun = async () => {
    if (!text.trim()) return;
    setStatus('loading');
    setResult(null);
    try {
      const data = await api.postBenchmark({
        text,
        speaker,
        language,
        runs,
        warmup,
      });
      setResult(data);
      setStatus(data.ok ? 'success' : 'error');
    } catch (e) {
      setResult({ ok: false, stdout: String(e), summary: {} });
      setStatus('error');
    }
  };

  return (
    <div className="section">
      <h2>Benchmark</h2>
      
      <div className="grid-2">
        <div className="form-group">
          <label>Speaker</label>
          <input value={speaker} onChange={e => setSpeaker(e.target.value)} />
        </div>
        <div className="form-group">
          <label>Language</label>
          <input value={language} onChange={e => setLanguage(e.target.value)} />
        </div>
      </div>

      <div className="grid-2">
        <div className="form-group">
          <label>Number of Runs</label>
          <input type="number" value={runs} onChange={e => setRuns(Number(e.target.value))} min={1} max={20} />
        </div>
        <div className="form-group">
          <label>Warmup Runs</label>
          <input type="number" value={warmup} onChange={e => setWarmup(Number(e.target.value))} min={0} max={10} />
        </div>
      </div>

      <div className="form-group">
        <label>Text</label>
        <textarea 
          value={text} 
          onChange={e => setText(e.target.value)}
          placeholder="Enter text for benchmark..."
        />
      </div>

      <button onClick={handleRun} disabled={status === 'loading' || !text.trim()}>
        {status === 'loading' ? <><span className="loading-spinner"></span>Running Benchmark...</> : 'Run Benchmark'}
      </button>

      {result && (
        <div style={{marginTop: '15px'}}>
          {result.ok ? (
            <>
              <div className="success-box">Benchmark completed!</div>
              
              {result.summary && Object.keys(result.summary).length > 0 && (
                <div className="metrics">
                  {Object.entries(result.summary).map(([key, value]) => (
                    <div key={key} className="metric-card">
                      <div className="metric-label">{key}</div>
                      <div className="metric-value">{typeof value === 'number' ? 
                        (key.includes('seconds') || key.includes('factor') ? value.toFixed(3) : value.toFixed(2)) : 
                        value}</div>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <div className="error-box">{result.stdout}</div>
          )}

          <button className="btn-secondary" style={{marginTop: '10px'}} onClick={() => setShowLogs(!showLogs)}>
            {showLogs ? 'Hide' : 'Show'} Logs
          </button>

          {showLogs && result?.stdout && (
            <div className="logs" style={{marginTop: '10px'}}>{result.stdout}</div>
          )}
        </div>
      )}
    </div>
  );
}

function OutputsTab() {
  const [status, setStatus] = useState<RequestStatus>('idle');
  const [files, setFiles] = useState<OutputsResponse | null>(null);

  const loadFiles = async () => {
    setStatus('loading');
    try {
      const data = await api.getOutputs();
      setFiles(data);
      setStatus('success');
    } catch (e) {
      setStatus('error');
    }
  };

  useEffect(() => {
    loadFiles();
  }, []);

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (epoch: number) => {
    return new Date(epoch * 1000).toLocaleString();
  };

  const copyPath = (path: string) => {
    navigator.clipboard.writeText(path);
  };

  return (
    <div className="section">
      <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '15px'}}>
        <h2>Outputs Library</h2>
        <button onClick={loadFiles} disabled={status === 'loading'}>
          {status === 'loading' ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {files && files.files.length > 0 ? (
        <div className="file-list">
          {files.files.map(file => (
            <div key={file.name} className="file-item">
              <span className="file-name">{file.name}</span>
              <span className="file-info">
                {formatSize(file.size_bytes)} • {formatDate(file.modified_epoch)}
              </span>
              <div className="file-actions">
                <audio controls src={`http://localhost:8001/api/outputs/${encodeURIComponent(file.name)}`}>
                  Your browser does not support audio.
                </audio>
                <button className="btn-secondary" onClick={() => copyPath(file.path)}>
                  Copy Path
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p>No output files found. Generate some audio first!</p>
      )}
    </div>
  );
}

export default App;
