import React, { useEffect, useState } from 'react';
import MobileHeader from '../../components/MobileHeader.jsx';
import { apiGet, playChimeTone } from '../../utils/api.js';

export default function OnboardingDeviceScreen({
  lang = 'en',
  onToggleLang,
  onBack,
  onContinue,
}) {
  const [diag, setDiag] = useState(null);
  const [loading, setLoading] = useState(true);
  const [chimePlaying, setChimePlaying] = useState(false);

  const loadDiagnostics = async () => {
    setLoading(true);
    try {
      const data = await apiGet('/api/diagnostics');
      setDiag(data);
    } catch {
      setDiag(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDiagnostics();
  }, []);

  const handleTestChime = () => {
    setChimePlaying(true);
    playChimeTone(1600);
    setTimeout(() => setChimePlaying(false), 1600);
  };

  const vsReachable = diag?.voicestudio?.reachable;

  return (
    <div className="bg-surface text-on-surface font-body-md text-body-md flex flex-col min-h-screen">
      <MobileHeader title="Onboarding Setup" lang={lang} onToggleLang={onToggleLang} />

      <main className="flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 pb-safe bg-surface flex-1">
        <div className="flex flex-col w-full pb-10">
          <div className="flex items-center justify-between py-space-sm mb-space-sm">
            <button
              type="button"
              onClick={onBack}
              className="min-h-[48px] px-space-sm rounded-lg flex items-center gap-space-xs text-on-surface hover:bg-surface-container-high transition-colors font-label-lg text-label-lg"
            >
              <span className="material-symbols-outlined text-[20px]">arrow_back</span>
              <span>Back</span>
            </button>
            <div className="inline-flex items-center gap-space-xs px-space-sm py-1 rounded-full bg-surface-container-high text-on-surface-variant font-label-sm text-label-sm uppercase tracking-wider">
              <span>Step 1 of 5</span>
            </div>
          </div>

          <div className="mb-space-md">
            <div className="grid grid-cols-5 gap-1.5 mb-2">
              <div className="h-2 rounded-full bg-primary" />
              <div className="h-2 rounded-full bg-surface-container-highest" />
              <div className="h-2 rounded-full bg-surface-container-highest" />
              <div className="h-2 rounded-full bg-surface-container-highest" />
              <div className="h-2 rounded-full bg-surface-container-highest" />
            </div>
            <div className="flex justify-between items-center text-on-surface-variant font-label-sm text-label-sm">
              <span className="font-bold text-primary">1. Device</span>
              <span className="opacity-60">2. Location</span>
              <span className="opacity-60">3. Voice</span>
              <span className="opacity-60">4. Test</span>
              <span className="opacity-60">5. Done</span>
            </div>
          </div>

          <div className="mb-space-md">
            <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface tracking-tight">
              System &amp; Audio Check
            </h1>
            <p className="font-label-lg text-label-lg text-primary font-medium mt-0.5">
              सेंसर डेटा और ऑडियो जांच
            </p>
          </div>

          <div className="flex flex-col gap-space-sm mb-space-md">
            {/* Card A: Snapshot & Telemetry Source */}
            <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
              <div className="flex items-start justify-between gap-space-xs mb-space-xs">
                <div className="flex items-center gap-space-sm min-w-0">
                  <div className="w-12 h-12 rounded-lg bg-surface-container flex items-center justify-center shrink-0 text-primary">
                    <span className="material-symbols-outlined text-[28px]">air</span>
                  </div>
                  <div className="min-w-0">
                    <h3 className="font-label-lg text-label-lg text-on-surface truncate">
                      {diag?.site?.name || 'AirCue Site'}
                    </h3>
                    <p className="font-body-sm text-body-sm text-on-surface-variant truncate">
                      {diag?.snapshot?.filename || 'Loading snapshot...'}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={loadDiagnostics}
                  aria-label="Refresh status"
                  className="min-w-[48px] min-h-[48px] flex items-center justify-center rounded-lg text-on-surface-variant hover:bg-surface-container"
                >
                  <span className={`material-symbols-outlined text-[22px] ${loading ? 'animate-spin' : ''}`}>
                    sync
                  </span>
                </button>
              </div>

              <div className="rounded-lg bg-surface-container-low p-space-sm space-y-1 text-on-surface-variant font-body-sm text-body-sm">
                <div className="flex justify-between items-center">
                  <span>Snapshot Rows</span>
                  <span className="font-semibold text-on-surface">
                    {diag ? `${diag.snapshot.row_count.toLocaleString()} rows (${diag.snapshot.locations_count} locations)` : '—'}
                  </span>
                </div>
                <div className="flex justify-between items-center">
                  <span>Message Bank</span>
                  <span className="font-semibold text-on-surface">
                    {diag ? `${diag.message_bank.reviewed}/${diag.message_bank.total} reviewed` : '—'}
                  </span>
                </div>
              </div>
            </div>

            {/* Card B: Audio & VoiceStudio Service */}
            <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
              <div className="flex items-start justify-between gap-space-xs mb-space-xs">
                <div className="flex items-center gap-space-sm min-w-0">
                  <div className="w-12 h-12 rounded-lg bg-secondary-container flex items-center justify-center shrink-0 text-on-secondary-container">
                    <span className="material-symbols-outlined text-[28px]">campaign</span>
                  </div>
                  <div className="min-w-0">
                    <h3 className="font-label-lg text-label-lg text-on-surface truncate">
                      Audio &amp; TTS Output
                    </h3>
                    <p className="font-body-sm text-body-sm text-on-surface-variant truncate">
                      Backend: {diag?.audio_backend || '—'} • {diag?.clips?.total_clips ?? 0} WAV clips
                    </p>
                  </div>
                </div>
                <div
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full font-label-sm text-label-sm self-center ${
                    vsReachable
                      ? 'bg-tertiary/10 text-tertiary'
                      : 'bg-surface-container-high text-on-surface-variant'
                  }`}
                >
                  <span>{vsReachable ? 'VoiceStudio Online' : 'Local Clips Ready'}</span>
                </div>
              </div>

              <div className="rounded-lg bg-surface-container-high/60 p-space-sm mt-2">
                <div className="flex items-center justify-between gap-space-sm">
                  <div className="min-w-0">
                    <p className="font-label-md text-label-md text-on-surface">
                      Browser Audio Check
                    </p>
                    <p className="font-body-sm text-body-sm text-on-surface-variant leading-tight">
                      Plays the 660Hz → 880Hz AirCue PA attention chime.
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={chimePlaying}
                    onClick={handleTestChime}
                    className="shrink-0 min-h-[48px] px-space-md rounded-lg bg-primary-container text-on-primary font-label-lg text-label-lg flex items-center gap-1.5 active:bg-primary shadow-sm"
                  >
                    <span className="material-symbols-outlined text-[18px]">music_note</span>
                    <span>{chimePlaying ? 'Playing...' : 'Test Chime'}</span>
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-col gap-space-sm pt-space-xs">
            <button
              type="button"
              onClick={onContinue}
              className="w-full min-h-[52px] rounded-lg bg-primary text-on-primary font-label-lg text-label-lg flex items-center justify-center gap-space-sm shadow-md hover:bg-primary-container transition-all"
            >
              <span>Continue to Location</span>
              <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
            </button>

            <button
              type="button"
              onClick={loadDiagnostics}
              className="w-full min-h-[48px] rounded-lg bg-surface-container-low hover:bg-surface-container text-on-surface font-label-md text-label-md flex items-center justify-center gap-1.5 transition-colors"
            >
              <span className={`material-symbols-outlined text-[18px] text-primary ${loading ? 'animate-spin' : ''}`}>
                autorenew
              </span>
              <span>{loading ? 'Checking backend...' : 'Re-check Backend Status'}</span>
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
