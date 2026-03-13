import { useState, useEffect, useCallback, useMemo } from 'react';
import axios from 'axios';
import {
  Download, RefreshCw, Radio, HardDrive, Clock,
  ExternalLink, AlertCircle, Play, X, Cpu, Hash,
  Wifi, Video, Database, Search, ArrowUpDown, ArrowUp, ArrowDown, Filter
} from 'lucide-react';
import './App.css';

// ─── Types ──────────────────────────────────────────────────────────────────

interface FileRecord {
  name: string;
  starttime?: string;
  endtime?: string;
  start?: string;
  end?: string;
}

interface DeviceInfo {
  model?: string;
  sn?: string;
  uuid?: string;
  macaddr?: string;
  version?: string;
  app_func?: number;
  [key: string]: unknown;
}

interface StorageInfo {
  sdcapacity?: number;
  sdspare?: number;
  capacity?: number;
  surplus?: number;
  ext_sdcapacity?: number;
  ext_sdspare?: number;
  ext_emmccapacity?: number;
  ext_emmcspare?: number;
  sdbrand?: string;
  [key: string]: unknown;
}

type ConnectionStatus = 'online' | 'offline' | 'checking';
type SortField = 'name' | 'date' | 'duration';
type SortDirection = 'asc' | 'desc';

const DASHCAM_IP = '193.168.0.1';

// ─── Helpers ────────────────────────────────────────────────────────────────

function humanSize(mb: number): string {
  if (mb >= 1024) return `${(mb / 1024).toFixed(1)} GB`;
  return `${mb.toFixed(0)} MB`;
}

function formatTimestamp(ts: string | undefined): string {
  if (!ts) return '—';
  try {
    const n = parseInt(ts, 10);
    if (n > 1e9) {
      const d = new Date(n * 1000);
      return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
        + ' ' + d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    }
  } catch { /* ignore */ }
  return ts || '—';
}

function getStartTime(file: FileRecord): string {
  return file.starttime || file.start || '';
}

function getEndTime(file: FileRecord): string {
  return file.endtime || file.end || '';
}

function getDuration(file: FileRecord): number {
  try {
    const s = parseInt(getStartTime(file), 10);
    const e = parseInt(getEndTime(file), 10);
    const diff = e - s;
    return diff > 0 ? diff : 0;
  } catch { return 0; }
}

function formatDuration(file: FileRecord): string {
  const diff = getDuration(file);
  if (diff <= 0) return '—';
  const min = Math.floor(diff / 60);
  const sec = diff % 60;
  return `${min}:${sec.toString().padStart(2, '0')}`;
}

// ─── App ────────────────────────────────────────────────────────────────────

function App() {
  const [status, setStatus] = useState<ConnectionStatus>('checking');
  const [deviceInfo, setDeviceInfo] = useState<DeviceInfo | null>(null);
  const [storageInfo, setStorageInfo] = useState<StorageInfo | null>(null);
  const [files, setFiles] = useState<FileRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  // Sort & filter state
  const [sortField, setSortField] = useState<SortField>('date');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');
  const [searchQuery, setSearchQuery] = useState('');

  // ── Fetch functions ──

  const checkStatus = useCallback(async () => {
    setStatus('checking');
    try {
      const resp = await axios.get('/api/status');
      const s = resp.data.status === 'online' ? 'online' : 'offline';
      setStatus(s);
    } catch {
      setStatus('offline');
    }
  }, []);

  const fetchDeviceInfo = useCallback(async () => {
    try {
      const resp = await axios.get('/api/info');
      const d = resp.data?.data ?? resp.data;
      const info: DeviceInfo = typeof d === 'string' ? JSON.parse(d) : d;
      setDeviceInfo(info);
    } catch { /* silent */ }
  }, []);

  const fetchStorage = useCallback(async () => {
    try {
      const resp = await axios.get('/api/storage');
      const raw = resp.data;
      // Normalize: backend may return data directly or nested under "data"
      const info: StorageInfo = (raw?.data && typeof raw.data === 'object' && !Array.isArray(raw.data))
        ? raw.data
        : raw;
      setStorageInfo(info);
    } catch { /* silent */ }
  }, []);

  const fetchFiles = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await axios.get('/api/files');
      let data = resp.data;

      // Handle various response shapes
      if (data && !Array.isArray(data)) {
        data = data.file || data.data || data.list || [];
        if (typeof data === 'string') {
          try { data = JSON.parse(data); } catch { data = []; }
        }
      }

      setFiles(Array.isArray(data) ? data : []);
    } catch {
      setError('Failed to fetch file list from the dashcam.');
    } finally {
      setLoading(false);
    }
  }, []);

  // ── Effects ──

  useEffect(() => {
    checkStatus();
    const interval = setInterval(checkStatus, 30000);
    return () => clearInterval(interval);
  }, [checkStatus]);

  useEffect(() => {
    if (status === 'online') {
      fetchDeviceInfo();
      fetchStorage();
      fetchFiles();
    }
  }, [status, fetchDeviceInfo, fetchStorage, fetchFiles]);

  // ── Sort & Filter ──

  const toggleSort = (field: SortField) => {
    if (sortField === field) {
      setSortDirection(d => d === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection(field === 'name' ? 'asc' : 'desc');
    }
  };

  const sortedFilteredFiles = useMemo(() => {
    let result = [...files];

    // Filter by search query
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      result = result.filter(f => f.name?.toLowerCase().includes(q));
    }

    // Sort
    result.sort((a, b) => {
      let cmp = 0;
      switch (sortField) {
        case 'name':
          cmp = (a.name || '').localeCompare(b.name || '');
          break;
        case 'date':
          cmp = parseInt(getStartTime(a) || '0', 10) - parseInt(getStartTime(b) || '0', 10);
          break;
        case 'duration':
          cmp = getDuration(a) - getDuration(b);
          break;
      }
      return sortDirection === 'asc' ? cmp : -cmp;
    });

    return result;
  }, [files, sortField, sortDirection, searchQuery]);

  // ── Actions ──

  const handleDownload = (filename: string) => {
    const clean = filename.replace(/^\//, '');
    window.open(`http://${DASHCAM_IP}/${clean}`, '_blank');
  };

  const handlePreview = (filename: string) => {
    const url = `http://${DASHCAM_IP}/${filename.replace(/^\//, '')}`;
    setPreviewUrl(url);
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text).then(() => {
      setToast('Copied to clipboard!');
      setTimeout(() => setToast(null), 2000);
    });
  };

  // ── Storage calculations ──
  // Backend may return sdcapacity/sdspare (from API_GetBaseInfo) or capacity/surplus
  const storageCapacity = storageInfo?.sdcapacity ?? storageInfo?.capacity ?? 0;
  const storageFree = storageInfo?.sdspare ?? storageInfo?.surplus ?? 0;
  const storageUsed = storageCapacity - storageFree;
  const storagePct = storageCapacity > 0 ? (storageUsed / storageCapacity) * 100 : 0;
  const storageFillClass = storagePct > 90 ? 'critical' : storagePct > 75 ? 'warning' : '';
  const hasExtStorage = (storageInfo?.ext_sdcapacity ?? 0) > 0 || (storageInfo?.ext_emmccapacity ?? 0) > 0;

  const rtspUrl = `rtsp://${DASHCAM_IP}/liveRTSP/av4`;

  const SortIcon = ({ field }: { field: SortField }) => {
    if (sortField !== field) return <ArrowUpDown size={12} className="sort-icon inactive" />;
    return sortDirection === 'asc'
      ? <ArrowUp size={12} className="sort-icon active" />
      : <ArrowDown size={12} className="sort-icon active" />;
  };

  // ── Render ──

  return (
    <div className="app">
      <div className="container">
        {/* ── Header ── */}
        <header>
          <div className="brand">
            <div className="logo-icon">
              <Radio size={24} strokeWidth={2.5} />
            </div>
            <h1>
              DDPAI Dashboard
              {deviceInfo?.model && <span>• {deviceInfo.model}</span>}
            </h1>
          </div>
          <div className="header-actions">
            <button
              className="btn btn-secondary"
              onClick={checkStatus}
              disabled={status === 'checking'}
            >
              <RefreshCw size={15} className={status === 'checking' ? 'spin' : ''} />
              Refresh
            </button>
            <div className={`status-badge ${status}`}>
              <div className="status-dot" />
              {status.toUpperCase()}
            </div>
          </div>
        </header>

        {/* ── Error ── */}
        {error && (
          <div className="error-card">
            <AlertCircle size={20} />
            <span>{error}</span>
          </div>
        )}

        {/* ── Offline ── */}
        {status === 'offline' && !error && (
          <div className="offline-card">
            <Wifi size={48} />
            <h2>Dashcam Offline</h2>
            <p>Connect to the dashcam's Wi-Fi network (DDPAI_XXXX) and ensure you can reach {DASHCAM_IP}.</p>
          </div>
        )}

        {/* ── Online Dashboard ── */}
        {status === 'online' && (
          <>
            {/* ── Stat Cards ── */}
            <div className="dashboard-grid">
              {/* Model */}
              <div className="stat-card">
                <Cpu size={18} className="stat-card-icon" />
                <div className="stat-card-label">Model</div>
                <div className="stat-card-value">
                  {deviceInfo ? (deviceInfo.model || '—') : <div className="skeleton" style={{ width: '80%', height: '1.1rem' }} />}
                </div>
              </div>

              {/* Firmware */}
              <div className="stat-card">
                <Hash size={18} className="stat-card-icon" />
                <div className="stat-card-label">Firmware</div>
                <div className="stat-card-value small">
                  {deviceInfo ? (deviceInfo.version || '—') : <div className="skeleton" style={{ width: '90%', height: '1.1rem' }} />}
                </div>
              </div>

              {/* Serial Number */}
              <div className="stat-card">
                <Database size={18} className="stat-card-icon" />
                <div className="stat-card-label">Serial Number</div>
                <div className="stat-card-value small">
                  {deviceInfo ? (deviceInfo.sn || '—') : <div className="skeleton" style={{ width: '100%', height: '1.1rem' }} />}
                </div>
              </div>

              {/* Recordings Count */}
              <div className="stat-card">
                <Video size={18} className="stat-card-icon" />
                <div className="stat-card-label">Recordings</div>
                <div className="stat-card-value">
                  {loading ? <div className="skeleton" style={{ width: '40%', height: '1.1rem' }} /> : files.length}
                </div>
              </div>

              {/* Storage */}
              <div className="stat-card storage-card">
                <HardDrive size={18} className="stat-card-icon" />
                <div className="stat-card-label">
                  SD Card Storage
                  {storageInfo?.sdbrand && <span className="storage-brand"> · {String(storageInfo.sdbrand)}</span>}
                </div>
                {storageInfo && storageCapacity > 0 ? (
                  <div className="storage-bar-wrapper">
                    <div className="storage-bar-track">
                      <div
                        className={`storage-bar-fill ${storageFillClass}`}
                        style={{ width: `${Math.min(storagePct, 100)}%` }}
                      />
                    </div>
                    <div className="storage-labels">
                      <span>{humanSize(storageUsed)} used</span>
                      <span>{humanSize(storageFree)} free of {humanSize(storageCapacity)}</span>
                    </div>
                    {hasExtStorage && (
                      <div className="ext-storage-info">
                        {(storageInfo.ext_sdcapacity ?? 0) > 0 && (
                          <span>Ext SD: {humanSize(storageInfo.ext_sdspare ?? 0)} free / {humanSize(storageInfo.ext_sdcapacity!)}</span>
                        )}
                        {(storageInfo.ext_emmccapacity ?? 0) > 0 && (
                          <span>eMMC: {humanSize(storageInfo.ext_emmcspare ?? 0)} free / {humanSize(storageInfo.ext_emmccapacity!)}</span>
                        )}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="stat-card-value small" style={{ marginTop: '0.5rem' }}>
                    {storageInfo ? (storageCapacity === 0 ? '⚠ No SD card detected' : 'No data') : <div className="skeleton" style={{ width: '100%', height: '8px', marginTop: '0.5rem' }} />}
                  </div>
                )}
              </div>

              {/* RTSP Live */}
              <div className="stat-card rtsp-card">
                <div style={{ flex: 1 }}>
                  <Radio size={18} className="stat-card-icon" />
                  <div className="stat-card-label">Live Stream (RTSP)</div>
                  <div
                    className="rtsp-url"
                    onClick={() => copyToClipboard(rtspUrl)}
                    title="Click to copy"
                  >
                    {rtspUrl}
                  </div>
                  <div className="rtsp-hint">Click to copy · Open with VLC, ffplay, or mpv</div>
                </div>
              </div>
            </div>

            {/* ── File List ── */}
            <div className="file-section">
              <div className="toolbar">
                <div className="section-header">
                  <HardDrive size={18} />
                  <h2>Recorded Videos</h2>
                </div>
                <div className="toolbar-spacer" />

                {/* Search */}
                <div className="search-box">
                  <Search size={14} className="search-icon" />
                  <input
                    type="text"
                    placeholder="Search files..."
                    value={searchQuery}
                    onChange={e => setSearchQuery(e.target.value)}
                    className="search-input"
                  />
                  {searchQuery && (
                    <button className="search-clear" onClick={() => setSearchQuery('')}>
                      <X size={12} />
                    </button>
                  )}
                </div>

                {/* Sort controls */}
                <div className="sort-controls">
                  <Filter size={13} className="sort-label-icon" />
                  <button
                    className={`btn btn-sort ${sortField === 'date' ? 'active' : ''}`}
                    onClick={() => toggleSort('date')}
                  >
                    Date <SortIcon field="date" />
                  </button>
                  <button
                    className={`btn btn-sort ${sortField === 'name' ? 'active' : ''}`}
                    onClick={() => toggleSort('name')}
                  >
                    Name <SortIcon field="name" />
                  </button>
                  <button
                    className={`btn btn-sort ${sortField === 'duration' ? 'active' : ''}`}
                    onClick={() => toggleSort('duration')}
                  >
                    Length <SortIcon field="duration" />
                  </button>
                </div>

                <span className="file-count">
                  {searchQuery ? `${sortedFilteredFiles.length} / ` : ''}{files.length} files
                </span>
                <button className="btn btn-secondary" onClick={fetchFiles} disabled={loading}>
                  <RefreshCw size={14} className={loading ? 'spin' : ''} />
                  Refresh
                </button>
              </div>

              <div className="file-list">
                {sortedFilteredFiles.length === 0 && !loading ? (
                  <div className="empty-state">
                    {searchQuery ? 'No files match your search.' : 'No recordings found on the device.'}
                  </div>
                ) : (
                  <table className="file-table">
                    <thead>
                      <tr>
                        <th className="sortable-th" onClick={() => toggleSort('name')}>
                          Filename <SortIcon field="name" />
                        </th>
                        <th className="sortable-th" onClick={() => toggleSort('date')}>
                          <Clock size={13} /> Recorded <SortIcon field="date" />
                        </th>
                        <th className="sortable-th" onClick={() => toggleSort('duration')}>
                          Duration <SortIcon field="duration" />
                        </th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sortedFilteredFiles.map((file, idx) => (
                        <tr key={idx}>
                          <td className="filename">{file.name}</td>
                          <td className="time-cell">{formatTimestamp(getStartTime(file))}</td>
                          <td className="duration-cell">{formatDuration(file)}</td>
                          <td>
                            <div className="action-buttons">
                              <button
                                className="btn btn-icon btn-play"
                                title="Preview"
                                onClick={() => handlePreview(file.name)}
                              >
                                <Play size={16} />
                              </button>
                              <button
                                className="btn btn-icon"
                                title="Download"
                                onClick={() => handleDownload(file.name)}
                              >
                                <Download size={16} />
                              </button>
                              <a
                                href={`http://${DASHCAM_IP}/${file.name.replace(/^\//, '')}`}
                                target="_blank"
                                rel="noreferrer"
                                className="btn btn-icon"
                                title="Direct Link"
                              >
                                <ExternalLink size={16} />
                              </a>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                {loading && <div className="loading-overlay"><RefreshCw size={20} className="spin" /> Loading…</div>}
              </div>
            </div>
          </>
        )}

        {/* ── Video Modal ── */}
        {previewUrl && (
          <div className="modal-overlay" onClick={() => setPreviewUrl(null)}>
            <div className="modal-content" onClick={e => e.stopPropagation()}>
              <div className="modal-header">
                <h3>Video Preview</h3>
                <button className="btn-close" onClick={() => setPreviewUrl(null)}>
                  <X size={20} />
                </button>
              </div>
              <div className="video-container">
                <video controls autoPlay className="preview-video">
                  <source src={previewUrl} type="video/mp4" />
                  Your browser does not support the video tag.
                </video>
              </div>
              <div className="modal-footer">{previewUrl}</div>
            </div>
          </div>
        )}

        {/* ── Toast ── */}
        <div className={`toast ${toast ? 'show' : ''}`}>{toast}</div>
      </div>
    </div>
  );
}

export default App;
