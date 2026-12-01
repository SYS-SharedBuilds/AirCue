import React, { useEffect, useState } from 'react';
import { apiGet } from '../../utils/api.js';
import MobileHeader from '../../components/MobileHeader.jsx';

export default function OnboardingReadyScreen({
  lang = 'en',
  onToggleLang,
  onBack,
  onEnterDashboard,
  onReviewSettings,
}) {
  const [cfg, setCfg] = useState(null);
  const [diag, setDiag] = useState(null);

  useEffect(() => {
    apiGet('/api/config').then((r) => setCfg(r.config)).catch(() => {});
    apiGet('/api/diagnostics').then(setDiag).catch(() => {});
  }, []);

  return (
    <div className="bg-background font-body-md text-body-md text-on-surface antialiased flex flex-col min-h-screen">
      <MobileHeader
        title="Setup Complete"
        lang={lang}
        onToggleLang={onToggleLang}
        onBack={onBack}
      />

      <main className="flex-1 flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 bg-background pb-safe">
        <div className="flex flex-col w-full pb-10 pt-4 gap-4">
          <div className="w-full bg-surface-container-lowest rounded-2xl p-space-md shadow-sm">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label-sm text-label-sm text-primary uppercase">
                Step 5 of 5 • Setup Complete
              </span>
              <span className="px-2 py-0.5 rounded-full bg-tertiary-container text-on-tertiary-container font-label-sm text-label-sm">
                100%
              </span>
            </div>
            <div className="w-full h-1.5 bg-primary rounded-full" />
          </div>

          <div className="w-full bg-surface-container-lowest rounded-2xl p-space-lg shadow-sm space-y-3">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-2xl bg-primary flex items-center justify-center text-on-primary">
                <span className="material-symbols-outlined text-[28px]">verified</span>
              </div>
              <div>
                <h2 className="font-headline-sm text-headline-sm text-on-surface">
                  AirCue Configuration Ready
                </h2>
                <p className="font-label-md text-label-md text-primary">
                  {cfg?.site?.name || 'Loading site...'}
                </p>
              </div>
            </div>

            <div className="rounded-xl bg-surface-container-low p-3 space-y-1.5 text-sm">
              <div className="flex justify-between">
                <span className="text-on-surface-variant">School Hours</span>
                <span className="font-semibold">
                  {cfg?.schedule?.start_time || '—'} – {cfg?.schedule?.end_time || '—'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-on-surface-variant">Agent Mode</span>
                <span className="font-semibold">{cfg?.agent?.mode || '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-on-surface-variant">Audio Backend</span>
                <span className="font-semibold">{cfg?.audio?.backend || '—'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-on-surface-variant">Pre-rendered Clips</span>
                <span className="font-semibold">{diag?.clips?.total_clips ?? '—'} WAVs</span>
              </div>
              <div className="flex justify-between">
                <span className="text-on-surface-variant">Cold Monitor</span>
                <span className="font-semibold">
                  {cfg?.trigger?.cold?.enabled ? 'Enabled' : 'Disabled (default)'}
                </span>
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-space-sm">
            <button
              type="button"
              onClick={onEnterDashboard}
              className="w-full h-14 rounded-xl bg-primary hover:bg-primary-container text-on-primary font-label-lg text-label-lg font-bold flex items-center justify-center gap-space-sm shadow-md"
            >
              <span>Open Voice PA &amp; Dashboard</span>
              <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
            </button>

            <button
              type="button"
              onClick={onReviewSettings}
              className="w-full h-12 rounded-xl bg-surface-container-lowest hover:bg-surface-container text-primary font-label-md text-label-md font-semibold flex items-center justify-center gap-space-xs shadow-sm"
            >
              <span className="material-symbols-outlined text-[18px]">tune</span>
              <span>Review All Settings</span>
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
