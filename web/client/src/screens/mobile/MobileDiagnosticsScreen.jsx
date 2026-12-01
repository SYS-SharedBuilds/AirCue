import React, { useEffect, useState } from 'react';
import MobileTabShell from '../../components/MobileTabShell.jsx';
import { apiGet } from '../../utils/api.js';

export default function MobileDiagnosticsScreen({
  lang = 'en',
  onToggleLang,
  activeTab = 'live_advisory',
  onSelectTab,
  onOpenSettings,
}) {
  const [diag, setDiag] = useState(null);
  const [loading, setLoading] = useState(true);
  const [micStatus, setMicStatus] = useState('idle');

  const runProbe = async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/diagnostics');
      setDiag(res);
    } catch {
      setDiag(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runProbe();
  }, []);

  const handleRequestMic = async () => {
    try {
      if (navigator.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        stream.getTracks().forEach((t) => t.stop());
        setMicStatus('granted');
      } else {
        setMicStatus('denied');
      }
    } catch {
      setMicStatus('denied');
    }
  };

  const handleExport = () => {
    if (!diag) return;
    const blob = new Blob([JSON.stringify(diag, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aircue-diagnostics-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <MobileTabShell
      subtitle="System Diagnostics"
      statusText={diag?.site?.name || 'System Probe'}
      activeTab={activeTab}
      onSelectTab={onSelectTab}
      onOpenSettings={onOpenSettings}
      lang={lang}
      onToggleLang={onToggleLang}
    >
      <div className="flex flex-col w-full space-y-space-md pt-space-sm">
        <section className="flex flex-col gap-space-sm bg-surface-container-lowest rounded-xl p-space-md shadow-sm">
          <div className="flex items-start justify-between gap-space-sm">
            <div>
              <h1 className="font-headline-sm text-headline-sm text-on-surface">
                System Health &amp; Diagnostics
              </h1>
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                Live backend probe via <code className="font-mono text-primary">/api/diagnostics</code>
              </p>
            </div>
            <button
              type="button"
              disabled={loading}
              onClick={runProbe}
              className="min-h-[44px] px-3.5 rounded-lg bg-primary text-on-primary font-label-md text-label-md flex items-center gap-1.5"
            >
              <span className={`material-symbols-outlined text-[18px] ${loading ? 'animate-spin' : ''}`}>
                {loading ? 'progress_activity' : 'refresh'}
              </span>
              <span>Re-probe</span>
            </button>
          </div>
        </section>

        {diag && (
          <section className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm space-y-2.5">
            <h2 className="font-headline-sm text-headline-sm text-on-surface">
              Backend Component Matrix
            </h2>

            {[
              {
                name: 'Dataset Snapshot',
                detail: `${diag.snapshot?.filename || '—'} (${(diag.snapshot?.row_count || 0).toLocaleString()} rows, ${diag.snapshot?.locations_count || 0} locations)`,
                ok: (diag.snapshot?.row_count || 0) > 0,
                badge: (diag.snapshot?.row_count || 0) > 0 ? 'LOADED' : 'MISSING',
              },
              {
                name: 'VoiceStudio TTS Service',
                detail: diag.voicestudio?.base_url || 'http://127.0.0.1:3900',
                ok: Boolean(diag.voicestudio?.reachable),
                badge: diag.voicestudio?.reachable ? 'ONLINE' : 'FALLBACK',
              },
              {
                name: 'Pre-rendered Audio Clips',
                detail: `Backend: ${diag.audio_backend} • ${diag.clips?.total_clips ?? 0} WAV files`,
                ok: (diag.clips?.total_clips || 0) > 0,
                badge: `${diag.clips?.total_clips ?? 0} CLIPS`,
              },
              {
                name: 'Message Bank',
                detail: `${diag.message_bank?.reviewed ?? 0} reviewed / ${diag.message_bank?.total ?? 0} total`,
                ok: (diag.message_bank?.total || 0) > 0,
                badge: `${diag.message_bank?.total ?? 0} ROWS`,
              },
              {
                name: 'OpenRouter API Key',
                detail: `Agent mode: ${diag.agent_mode}`,
                ok: Boolean(diag.has_openrouter_key),
                badge: diag.has_openrouter_key ? 'CONFIGURED' : 'NOT SET',
              },
              {
                name: 'OpenAQ API Key',
                detail: 'Ground station telemetry provider',
                ok: Boolean(diag.has_openaq_key),
                badge: diag.has_openaq_key ? 'CONFIGURED' : 'NOT SET',
              },
            ].map((row) => (
              <div
                key={row.name}
                className="p-3 rounded-lg bg-surface-container flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <p className="font-label-md text-label-md font-bold text-on-surface">
                    {row.name}
                  </p>
                  <p className="font-label-sm text-label-sm text-on-surface-variant truncate">
                    {row.detail}
                  </p>
                </div>
                <span
                  className={`px-2 py-0.5 rounded font-label-sm text-label-sm font-bold shrink-0 ${
                    row.ok
                      ? 'bg-tertiary-fixed text-on-tertiary-fixed'
                      : 'bg-surface-container-highest text-on-surface-variant'
                  }`}
                >
                  {row.badge}
                </span>
              </div>
            ))}
          </section>
        )}

        <section className="flex flex-col gap-2 bg-surface-container-lowest rounded-xl p-space-md shadow-sm">
          <button
            type="button"
            onClick={handleRequestMic}
            className="w-full min-h-[48px] px-4 rounded-lg bg-primary text-on-primary font-label-md text-label-md flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[20px]">mic</span>
            <span>
              {micStatus === 'granted'
                ? 'Microphone Access Granted'
                : micStatus === 'denied'
                  ? 'Microphone Denied — Check Browser Permissions'
                  : 'Test Browser Microphone Permission'}
            </span>
          </button>

          <button
            type="button"
            onClick={handleExport}
            className="w-full min-h-[48px] px-4 rounded-lg bg-surface-container-high text-on-surface font-label-md text-label-md flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[18px]">download</span>
            <span>Export Diagnostics (.JSON)</span>
          </button>
        </section>
      </div>
    </MobileTabShell>
  );
}
