import React, { useEffect, useState } from 'react';
import MobileHeader from '../../components/MobileHeader.jsx';
import { apiGet, apiPost, playClipUrl, stopAudio } from '../../utils/api.js';

export default function OnboardingVoiceScreen({
  lang = 'en',
  onToggleLang,
  onBack,
  onContinue,
}) {
  const [diag, setDiag] = useState(null);
  const [agentMode, setAgentMode] = useState('bank'); // 'bank' | 'live' | 'hybrid'
  const [audioBackend, setAudioBackend] = useState('beep');
  const [sampleClip, setSampleClip] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiGet('/api/diagnostics').then(setDiag).catch(() => {});
    apiGet('/api/config')
      .then((res) => {
        const c = res.config || {};
        setAgentMode(c.agent?.mode || 'bank');
        setAudioBackend(c.audio?.backend || 'beep');
      })
      .catch(() => {});
    apiGet('/api/bank?limit=1')
      .then((res) => {
        if (res.items?.length) setSampleClip(res.items[0]);
      })
      .catch(() => {});
  }, []);

  const handlePlaySample = () => {
    if (playing) {
      stopAudio();
      setPlaying(false);
      return;
    }
    if (sampleClip?.clip_url) {
      setPlaying(true);
      playClipUrl(sampleClip.clip_url, () => setPlaying(false));
    }
  };

  const handleSaveAndContinue = async (nextRoute) => {
    setSaving(true);
    try {
      await apiPost('/api/config', {
        config: {
          agent: { mode: agentMode },
          audio: { backend: audioBackend },
        },
      });
      onContinue?.(nextRoute);
    } finally {
      setSaving(false);
    }
  };

  const vsVoices = diag?.voicestudio?.voices || [];

  return (
    <div className="bg-surface text-on-surface font-body-md text-body-md flex flex-col min-h-screen">
      <MobileHeader title="Onboarding Setup" lang={lang} onToggleLang={onToggleLang} />

      <main className="flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 pb-safe bg-surface flex-1">
        <div className="flex flex-col w-full pb-10">
          <section className="w-full pt-4 pb-3">
            <div className="flex items-center justify-between gap-space-sm mb-3">
              <button
                type="button"
                onClick={onBack}
                aria-label="Back to Location"
                className="min-h-[48px] min-w-[48px] flex items-center justify-center rounded-full bg-surface-container-high text-on-surface"
              >
                <span className="material-symbols-outlined text-[20px]">arrow_back</span>
              </button>
              <span className="font-label-sm text-label-sm text-primary font-bold uppercase tracking-wider">
                Step 3 of 5 • Voice &amp; Agent Mode
              </span>
              <div className="w-12" />
            </div>
            <div className="w-full bg-surface-container-highest h-2 rounded-full overflow-hidden p-0.5 flex gap-1">
              <div className="h-full rounded-full bg-primary flex-1" />
              <div className="h-full rounded-full bg-primary flex-1" />
              <div className="h-full rounded-full bg-primary-container flex-1" />
              <div className="h-full rounded-full bg-surface-container-high flex-1" />
              <div className="h-full rounded-full bg-surface-container-high flex-1" />
            </div>
          </section>

          <header className="w-full mt-2 mb-5">
            <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface font-bold">
              Voice Pipeline &amp; TTS Backend
            </h1>
            <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
              Configure <code className="font-mono text-primary">agent.mode</code> and{' '}
              <code className="font-mono text-primary">audio.backend</code> in{' '}
              <code className="font-mono text-primary">configs/aircue.yaml</code>.
            </p>
          </header>

          {/* Agent Mode Selection */}
          <div className="flex flex-col gap-space-sm mb-5">
            <h2 className="font-label-md text-label-md text-on-surface uppercase">
              Wording Source (agent.mode)
            </h2>
            {[
              {
                id: 'bank',
                title: 'Message Bank (Field Default)',
                desc: `Pre-validated offline clips from data/message_bank.jsonl (${diag?.message_bank?.total ?? '—'} entries).`,
              },
              {
                id: 'hybrid',
                title: 'Hybrid (Bank + Live LLM)',
                desc: 'Uses reviewed bank when available; falls back to OpenRouter LLM with rule validator.',
              },
              {
                id: 'live',
                title: 'Live LLM Generation',
                desc: 'Generates fresh scenario wording via OpenRouter with deterministic fallback.',
              },
            ].map((m) => {
              const active = agentMode === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setAgentMode(m.id)}
                  className={`w-full text-left rounded-2xl bg-surface-container-lowest p-4 transition-all ${
                    active ? 'shadow-[0_0_0_2px_#007A78]' : 'shadow-sm'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-headline-sm text-headline-sm text-on-surface font-bold">
                      {m.title}
                    </span>
                    <span
                      className={`w-5 h-5 rounded-full flex items-center justify-center ${
                        active ? 'bg-primary text-on-primary' : 'bg-surface-container-highest'
                      }`}
                    >
                      {active && <span className="w-2 h-2 rounded-full bg-on-primary" />}
                    </span>
                  </div>
                  <p className="font-body-sm text-body-sm text-on-surface-variant mt-1">
                    {m.desc}
                  </p>
                </button>
              );
            })}
          </div>

          {/* TTS Backend Selection */}
          <div className="rounded-2xl bg-surface-container-lowest p-4 shadow-sm mb-5 space-y-3">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-bold">
              Audio Backend (audio.backend)
            </h2>
            <div className="grid grid-cols-2 gap-2">
              {[
                { id: 'voicestudio', label: 'VoiceStudio (Local)' },
                { id: 'piper', label: 'Piper TTS' },
                { id: 'gtts', label: 'gTTS' },
                { id: 'beep', label: 'Beep Tone' },
              ].map((b) => (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => setAudioBackend(b.id)}
                  className={`min-h-[48px] px-3 rounded-xl font-label-md text-label-md transition-colors ${
                    audioBackend === b.id
                      ? 'bg-primary-container text-on-primary font-semibold'
                      : 'bg-surface-container-low text-on-surface'
                  }`}
                >
                  {b.label}
                </button>
              ))}
            </div>

            <div className="p-3 rounded-xl bg-surface-container-low text-body-sm text-on-surface-variant">
              VoiceStudio ({diag?.voicestudio?.base_url || 'http://127.0.0.1:3900'}):{' '}
              <strong className="text-on-surface">
                {diag?.voicestudio?.reachable
                  ? `Online (${vsVoices.length} voices)`
                  : 'Unreachable (fallback chain active)'}
              </strong>
            </div>

            {sampleClip && (
              <div className="p-3 rounded-xl bg-surface-container-low flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-label-sm text-label-sm text-primary uppercase">
                    Sample Clip ({sampleClip.bank_key})
                  </p>
                  <p className="font-body-sm text-body-sm text-on-surface truncate">
                    {sampleClip.text}
                  </p>
                </div>
                {sampleClip.clip_url && (
                  <button
                    type="button"
                    onClick={handlePlaySample}
                    className="min-h-[44px] px-3 rounded-lg bg-primary text-on-primary font-label-md text-label-md shrink-0"
                  >
                    {playing ? 'Stop' : 'Play'}
                  </button>
                )}
              </div>
            )}
          </div>

          <footer className="w-full mt-2 flex flex-col gap-3">
            <button
              type="button"
              disabled={saving}
              onClick={() => handleSaveAndContinue('test')}
              className="w-full min-h-[52px] px-6 rounded-xl bg-primary hover:bg-primary-container text-on-primary font-label-lg text-label-lg font-bold flex items-center justify-center gap-2 shadow-md"
            >
              <span>{saving ? 'Saving...' : 'Save & Continue to Audio Test'}</span>
              <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
            </button>

            <button
              type="button"
              onClick={() => handleSaveAndContinue('clone')}
              className="w-full min-h-[48px] px-6 rounded-xl bg-surface-container-lowest hover:bg-surface-container text-primary font-label-md text-label-md font-semibold flex items-center justify-center gap-2 shadow-sm"
            >
              <span className="material-symbols-outlined text-[18px]">mic</span>
              <span>Record Microphone Sample</span>
            </button>
          </footer>
        </div>
      </main>
    </div>
  );
}
