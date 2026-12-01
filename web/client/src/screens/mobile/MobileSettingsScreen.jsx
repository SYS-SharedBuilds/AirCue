import React, { useEffect, useState } from 'react';
import MobileTabShell from '../../components/MobileTabShell.jsx';
import { apiGet, apiPost, playChimeTone } from '../../utils/api.js';

function Switch({ checked, onToggle, label }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      onClick={onToggle}
      className={`relative inline-flex h-8 w-14 shrink-0 cursor-pointer rounded-full p-0.5 transition-colors ${
        checked ? 'bg-primary-container' : 'bg-surface-container-highest'
      }`}
    >
      <span
        className={`inline-block h-7 w-7 transform rounded-full bg-surface-container-lowest shadow-sm transition ${
          checked ? 'translate-x-6' : 'translate-x-0.5'
        }`}
      />
    </button>
  );
}

export default function MobileSettingsScreen({
  lang = 'en',
  onToggleLang,
  activeTab = 'timeline',
  onSelectTab,
  onEnrollVoice,
}) {
  const [cfg, setCfg] = useState(null);
  const [saving, setSaving] = useState(false);
  const [savedBanner, setSavedBanner] = useState(false);

  useEffect(() => {
    apiGet('/api/config')
      .then((res) => setCfg(res.config))
      .catch(() => {});
  }, []);

  const savePartial = async (updates) => {
    setSaving(true);
    try {
      const res = await apiPost('/api/config', { config: updates });
      if (res.config) setCfg(res.config);
      setSavedBanner(true);
      setTimeout(() => setSavedBanner(false), 1800);
    } finally {
      setSaving(false);
    }
  };

  if (!cfg) {
    return (
      <MobileTabShell
        subtitle="Settings & Controls"
        activeTab={activeTab}
        onSelectTab={onSelectTab}
        lang={lang}
        onToggleLang={onToggleLang}
      >
        <div className="p-6 text-center text-on-surface-variant">Loading configs/aircue.yaml...</div>
      </MobileTabShell>
    );
  }

  const heatEnabled = Boolean(cfg.trigger?.heat?.enabled);
  const coldEnabled = Boolean(cfg.trigger?.cold?.enabled);
  const chimeEnabled = Boolean(cfg.tts?.postprocess?.chime_enabled);
  const defaultLang = cfg.messages?.default_language || 'en';
  const defaultTone = cfg.messages?.default_tone || 'neutral';

  return (
    <MobileTabShell
      subtitle="Settings & Controls"
      statusText={`${cfg.site?.name || 'AirCue'} • ${saving ? 'Saving...' : 'Synced'}`}
      activeTab={activeTab}
      onSelectTab={onSelectTab}
      lang={lang}
      onToggleLang={onToggleLang}
    >
      <div className="flex flex-col w-full gap-space-lg pb-10 pt-space-sm">
        <header className="flex flex-col gap-space-xs">
          <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface">
            System Settings
          </h1>
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            Live read/write to <code className="font-mono text-primary">configs/aircue.yaml</code>
          </p>
          {savedBanner && (
            <div className="px-3 py-1.5 rounded-lg bg-tertiary-fixed text-on-tertiary-fixed text-xs font-bold w-fit">
              Saved to configs/aircue.yaml
            </div>
          )}
        </header>

        {/* Monitors */}
        <section className="bg-surface-container-lowest rounded-2xl p-space-md shadow-sm space-y-4">
          <h2 className="font-headline-sm text-headline-sm text-on-surface">
            Trigger Monitors
          </h2>
          <div className="flex items-center justify-between">
            <div>
              <p className="font-label-lg text-label-lg text-on-surface">HeatMonitor</p>
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                H1 ≥ 32°C, H2 ≥ 38°C, H3 ≥ 43°C ({cfg.trigger?.heat?.metric})
              </p>
            </div>
            <Switch
              checked={heatEnabled}
              onToggle={() => savePartial({ trigger: { heat: { enabled: !heatEnabled } } })}
              label="Toggle HeatMonitor"
            />
          </div>

          <div className="flex items-center justify-between">
            <div>
              <p className="font-label-lg text-label-lg text-on-surface">
                ColdMonitor (Optional)
              </p>
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                C1 ≤ 10.0°C school precaution (off by default)
              </p>
            </div>
            <Switch
              checked={coldEnabled}
              onToggle={() => savePartial({ trigger: { cold: { enabled: !coldEnabled } } })}
              label="Toggle ColdMonitor"
            />
          </div>
        </section>

        {/* Language & Tone */}
        <section className="bg-surface-container-lowest rounded-2xl p-space-md shadow-sm space-y-4">
          <h2 className="font-headline-sm text-headline-sm text-on-surface">
            Language, Tone &amp; Audio
          </h2>

          <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-surface-container">
            {[
              { id: 'en', label: 'English (en)' },
              { id: 'hi', label: 'हिन्दी (hi)' },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => savePartial({ messages: { default_language: m.id } })}
                className={`min-h-[44px] rounded-lg font-label-md text-label-md ${
                  defaultLang === m.id
                    ? 'bg-surface-container-lowest text-primary font-bold shadow-sm'
                    : 'text-on-surface-variant'
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-surface-container">
            {[
              { id: 'neutral', label: 'Neutral' },
              { id: 'young', label: 'Young' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => savePartial({ messages: { default_tone: t.id } })}
                className={`min-h-[44px] rounded-lg font-label-md text-label-md ${
                  defaultTone === t.id
                    ? 'bg-surface-container-lowest text-primary font-bold shadow-sm'
                    : 'text-on-surface-variant'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="flex items-center justify-between">
            <div>
              <p className="font-label-lg text-label-lg text-on-surface">PA Attention Chime</p>
              <p className="font-body-sm text-body-sm text-on-surface-variant">
                660Hz → 880Hz chime in postprocess
              </p>
            </div>
            <Switch
              checked={chimeEnabled}
              onToggle={() =>
                savePartial({ tts: { postprocess: { chime_enabled: !chimeEnabled } } })
              }
              label="Toggle Attention Chime"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => playChimeTone(1600)}
              className="min-h-[48px] rounded-xl bg-primary text-on-primary font-label-md text-label-md"
            >
              Test Chime
            </button>
            <button
              type="button"
              onClick={onEnrollVoice}
              className="min-h-[48px] rounded-xl bg-surface-container-high text-primary font-label-md text-label-md"
            >
              Mic Recorder
            </button>
          </div>
        </section>
      </div>
    </MobileTabShell>
  );
}
