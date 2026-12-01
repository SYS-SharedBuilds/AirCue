import React, { useEffect, useState } from 'react';
import MobileHeader from '../../components/MobileHeader.jsx';
import { apiGet, apiPost } from '../../utils/api.js';

export default function OnboardingLocationScreen({
  lang = 'en',
  onToggleLang,
  onContinue,
  onSaveDraft,
}) {
  const [siteName, setSiteName] = useState('');
  const [startTime, setStartTime] = useState('08:00');
  const [endTime, setEndTime] = useState('15:00');
  const [slots, setSlots] = useState({});
  const [defaultLanguage, setDefaultLanguage] = useState('en');
  const [defaultTone, setDefaultTone] = useState('neutral');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiGet('/api/config')
      .then((res) => {
        const c = res.config || {};
        setSiteName(c.site?.name || '');
        setStartTime(c.schedule?.start_time || '08:00');
        setEndTime(c.schedule?.end_time || '15:00');
        setSlots(c.schedule?.outdoor_slots || {});
        setDefaultLanguage(c.messages?.default_language || 'en');
        setDefaultTone(c.messages?.default_tone || 'neutral');
      })
      .catch(() => {});
  }, []);

  const handleSave = async (nextAction) => {
    setSaving(true);
    try {
      await apiPost('/api/config', {
        config: {
          site: { name: siteName },
          schedule: { start_time: startTime, end_time: endTime, outdoor_slots: slots },
          messages: { default_language: defaultLanguage, default_tone: defaultTone },
        },
      });
      nextAction?.();
    } finally {
      setSaving(false);
    }
  };

  const updateSlotTime = (key, field, value) => {
    setSlots((prev) => ({
      ...prev,
      [key]: { ...prev[key], [field]: value },
    }));
  };

  return (
    <div className="bg-surface text-on-surface font-body-md text-body-md flex flex-col min-h-screen">
      <MobileHeader title="Onboarding Setup" lang={lang} onToggleLang={onToggleLang} />

      <main className="flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 pb-safe bg-surface flex-1">
        <div className="flex flex-col w-full pb-10 space-y-5 pt-space-sm">
          <div className="bg-surface-container-low rounded-2xl p-4 shadow-sm">
            <div className="flex items-center justify-between mb-2">
              <span className="font-label-sm text-label-sm text-primary uppercase tracking-wider">
                Step 2 of 5 • Campus Profile
              </span>
              <span className="font-label-sm text-label-sm text-secondary font-bold">40%</span>
            </div>
            <div className="grid grid-cols-5 gap-1.5 h-1.5 rounded-full overflow-hidden bg-surface-container-highest">
              <div className="bg-primary rounded-full" />
              <div className="bg-primary rounded-full" />
              <div className="bg-surface-container-highest rounded-full" />
              <div className="bg-surface-container-highest rounded-full" />
              <div className="bg-surface-container-highest rounded-full" />
            </div>
          </div>

          <div className="space-y-1 px-0.5">
            <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface tracking-tight">
              School &amp; Schedule Setup
            </h1>
            <p className="font-body-sm text-body-sm text-on-surface-variant">
              Saved directly to <code className="font-mono text-primary">configs/aircue.yaml</code>.
            </p>
          </div>

          {/* Site Name */}
          <div className="bg-surface-container-lowest rounded-2xl p-4 shadow-sm space-y-4">
            <h2 className="font-headline-sm text-headline-sm text-on-surface">
              Site &amp; Hours
            </h2>
            <div className="space-y-1.5">
              <label htmlFor="site-name" className="font-label-md text-label-md text-on-surface">
                Deployment Site Name
              </label>
              <input
                id="site-name"
                type="text"
                value={siteName}
                onChange={(e) => setSiteName(e.target.value)}
                className="w-full min-h-[48px] px-4 bg-surface-container-low rounded-xl border-0 text-on-surface font-body-md"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="font-label-sm text-label-sm text-on-surface-variant">
                  School Start
                </label>
                <input
                  type="time"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  className="w-full min-h-[44px] px-3 bg-surface-container-low rounded-xl border-0"
                />
              </div>
              <div className="space-y-1">
                <label className="font-label-sm text-label-sm text-on-surface-variant">
                  School End
                </label>
                <input
                  type="time"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  className="w-full min-h-[44px] px-3 bg-surface-container-low rounded-xl border-0"
                />
              </div>
            </div>
          </div>

          {/* Outdoor Slots */}
          <div className="bg-surface-container-lowest rounded-2xl p-4 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-headline-sm text-headline-sm text-on-surface">
                Outdoor Activity Slots
              </h2>
              <span className="px-2.5 py-1 rounded-full bg-secondary-container text-on-secondary-container font-label-sm text-label-sm font-bold">
                {Object.keys(slots).length} Slots
              </span>
            </div>

            {Object.entries(slots).map(([key, slot]) => (
              <div
                key={key}
                className="p-3 bg-surface-container-low rounded-xl flex flex-col gap-2"
              >
                <span className="font-label-lg text-label-lg text-on-surface font-semibold">
                  {slot.name || key}
                </span>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="time"
                    value={slot.start || '08:00'}
                    onChange={(e) => updateSlotTime(key, 'start', e.target.value)}
                    className="px-2 py-1.5 rounded-lg bg-surface-container-lowest border-0 text-sm"
                  />
                  <input
                    type="time"
                    value={slot.end || '08:30'}
                    onChange={(e) => updateSlotTime(key, 'end', e.target.value)}
                    className="px-2 py-1.5 rounded-lg bg-surface-container-lowest border-0 text-sm"
                  />
                </div>
              </div>
            ))}
          </div>

          {/* Default Language & Tone */}
          <div className="bg-surface-container-lowest rounded-2xl p-4 shadow-sm space-y-4">
            <h2 className="font-headline-sm text-headline-sm text-on-surface">
              Broadcast Language &amp; Tone
            </h2>
            <div className="grid grid-cols-2 p-1 rounded-xl bg-surface-container-low gap-1">
              {[
                { id: 'en', label: 'English (en)' },
                { id: 'hi', label: 'हिन्दी (hi)' },
              ].map((l) => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => setDefaultLanguage(l.id)}
                  className={`min-h-[44px] rounded-lg font-label-md text-label-md transition-colors ${
                    defaultLanguage === l.id
                      ? 'bg-primary text-on-primary font-bold shadow-sm'
                      : 'text-on-surface-variant'
                  }`}
                >
                  {l.label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 p-1 rounded-xl bg-surface-container-low gap-1">
              {[
                { id: 'neutral', label: 'Neutral' },
                { id: 'young', label: 'Young / Gentle' },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setDefaultTone(t.id)}
                  className={`min-h-[44px] rounded-lg font-label-md text-label-md transition-colors ${
                    defaultTone === t.id
                      ? 'bg-secondary-container text-on-secondary-container font-bold shadow-sm'
                      : 'text-on-surface-variant'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="pt-2 space-y-3">
            <button
              type="button"
              disabled={saving}
              onClick={() => handleSave(onContinue)}
              className="w-full min-h-[52px] px-6 py-3.5 bg-primary-container hover:bg-primary text-on-primary rounded-xl font-label-lg text-label-lg flex items-center justify-center gap-2 shadow-lg transition-all"
            >
              <span>{saving ? 'Saving to aircue.yaml...' : 'Save & Continue to Voice'}</span>
              <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
            </button>

            <button
              type="button"
              onClick={() => handleSave(onSaveDraft)}
              className="w-full min-h-[48px] px-4 py-2.5 bg-surface-container hover:bg-surface-container-high text-on-surface-variant rounded-xl font-label-md text-label-md flex items-center justify-center gap-1.5"
            >
              <span className="material-symbols-outlined text-[18px]">bookmark</span>
              <span>Save &amp; Exit</span>
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
