import React, { useEffect, useState } from 'react';
import MobileHeader from '../../components/MobileHeader.jsx';
import { apiGet, playChimeTone, playClipUrl, stopAudio } from '../../utils/api.js';

export default function OnboardingTestScreen({
  lang = 'en',
  onToggleLang,
  onBackToVoice,
  onComplete,
}) {
  const [items, setItems] = useState([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [chimeActive, setChimeActive] = useState(false);

  useEffect(() => {
    apiGet('/api/bank?limit=6')
      .then((res) => setItems(res.items || []))
      .catch(() => {});
  }, []);

  const current = items[selectedIdx];

  const handlePlay = () => {
    if (isPlaying) {
      stopAudio();
      setIsPlaying(false);
      return;
    }
    if (current?.clip_url) {
      setIsPlaying(true);
      playClipUrl(current.clip_url, () => setIsPlaying(false));
    }
  };

  const handleChime = () => {
    setChimeActive(true);
    playChimeTone(1600);
    setTimeout(() => setChimeActive(false), 1600);
  };

  return (
    <div className="bg-surface text-on-surface font-body-md text-body-md flex flex-col min-h-screen">
      <MobileHeader title="Onboarding Setup" lang={lang} onToggleLang={onToggleLang} />

      <main className="flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 pb-safe bg-surface flex-1">
        <div className="flex flex-col w-full pb-10 pt-4 gap-4">
          <div className="flex items-center justify-between">
            <span className="font-label-sm text-label-sm text-primary uppercase font-semibold">
              Step 4 of 5 • Audio Test &amp; Preview
            </span>
            <span className="font-label-sm text-label-sm text-on-surface-variant">80%</span>
          </div>
          <div className="w-full h-1.5 bg-surface-container-highest rounded-full overflow-hidden flex">
            <div className="w-4/5 h-full bg-primary-container rounded-full" />
          </div>

          <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface">
            Audition Message Bank Clips
          </h1>

          {/* Scenario selector from real message_bank.jsonl */}
          <div className="flex gap-2 overflow-x-auto pb-1">
            {items.map((item, idx) => (
              <button
                key={item.bank_key}
                type="button"
                onClick={() => {
                  stopAudio();
                  setIsPlaying(false);
                  setSelectedIdx(idx);
                }}
                className={`px-3.5 py-2.5 rounded-lg font-label-md text-label-md shrink-0 min-h-[44px] ${
                  idx === selectedIdx
                    ? 'bg-primary text-on-primary font-semibold'
                    : 'bg-surface-container-high text-on-surface'
                }`}
              >
                {item.slot} ({item.language.toUpperCase()})
              </button>
            ))}
          </div>

          {current && (
            <section className="w-full bg-surface-container-lowest rounded-xl shadow-md p-4 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="font-label-sm text-label-sm text-primary font-mono">
                  {current.bank_key}
                </span>
                <span className="px-2 py-0.5 rounded bg-surface-container text-xs">
                  {current.tone}
                </span>
              </div>

              <p className="font-body-md text-body-md text-on-surface p-3 rounded-lg bg-surface-container-low">
                {current.text}
              </p>

              <button
                type="button"
                disabled={!current.clip_url}
                onClick={handlePlay}
                className="w-full min-h-[48px] rounded-lg bg-primary text-on-primary font-label-lg text-label-lg flex items-center justify-center gap-2"
              >
                <span className="material-symbols-outlined text-[22px]">
                  {isPlaying ? 'stop' : 'play_arrow'}
                </span>
                <span>
                  {current.clip_url
                    ? isPlaying
                      ? 'Stop Clip'
                      : 'Play Pre-rendered WAV'
                    : 'No WAV rendered for this key'}
                </span>
              </button>
            </section>
          )}

          <button
            type="button"
            disabled={chimeActive}
            onClick={handleChime}
            className="w-full min-h-[48px] rounded-lg bg-secondary text-on-secondary font-label-lg text-label-lg flex items-center justify-center gap-2"
          >
            <span className="material-symbols-outlined text-[20px]">campaign</span>
            <span>{chimeActive ? 'Playing Chime...' : 'Play Attention Chime'}</span>
          </button>

          <div className="flex flex-col gap-3 pt-2">
            <button
              type="button"
              onClick={onComplete}
              className="w-full min-h-[52px] px-6 py-3.5 rounded-lg bg-primary-container hover:bg-primary text-on-primary font-headline-sm text-headline-sm font-bold flex items-center justify-center gap-2 shadow-lg"
            >
              <span>Complete Setup</span>
              <span className="material-symbols-outlined text-[22px]">arrow_forward</span>
            </button>

            <button
              type="button"
              onClick={onBackToVoice}
              className="w-full min-h-[48px] px-4 py-2.5 rounded-lg bg-surface-container-low text-on-surface font-label-lg text-label-lg"
            >
              Back to Voice Settings
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
