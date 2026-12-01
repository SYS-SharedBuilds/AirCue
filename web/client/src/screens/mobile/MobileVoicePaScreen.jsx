import React, { useEffect, useState } from 'react';
import MobileTabShell from '../../components/MobileTabShell.jsx';
import { apiGet, apiPost, playClipUrl, stopAudio } from '../../utils/api.js';

export default function MobileVoicePaScreen({
  lang = 'en',
  onToggleLang,
  activeTab = 'voice_pa',
  onSelectTab,
  onOpenSettings,
}) {
  const [items, setItems] = useState([]);
  const [summary, setSummary] = useState({ total: 0, reviewed: 0, pending: 0 });
  const [filter, setFilter] = useState('all'); // 'all' | 'pending' | 'reviewed'
  const [slotFilter, setSlotFilter] = useState('');
  const [playingKey, setPlayingKey] = useState(null);
  const [editingKey, setEditingKey] = useState(null);
  const [editText, setEditText] = useState('');
  const [siteName, setSiteName] = useState('AirCue');
  const [loading, setLoading] = useState(true);

  const loadBank = async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({ filter, limit: '30' });
      if (slotFilter) qs.set('slot', slotFilter);
      const data = await apiGet(`/api/bank?${qs.toString()}`);
      setItems(data.items || []);
      setSummary(data.summary || { total: 0, reviewed: 0, pending: 0 });
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBank();
  }, [filter, slotFilter]);

  useEffect(() => {
    apiGet('/api/config')
      .then((res) => setSiteName(res.config?.site?.name || 'AirCue'))
      .catch(() => {});
  }, []);

  const handlePlay = (item) => {
    if (playingKey === item.bank_key) {
      stopAudio();
      setPlayingKey(null);
      return;
    }
    if (item.clip_url) {
      setPlayingKey(item.bank_key);
      playClipUrl(item.clip_url, () => setPlayingKey(null));
    }
  };

  const handleReview = async (bankKey, reviewed, textOverride) => {
    const res = await apiPost('/api/bank/review', {
      bank_key: bankKey,
      reviewed,
      reviewer: 'school_staff',
      text: textOverride,
    });
    if (res.ok) {
      setEditingKey(null);
      await loadBank();
    }
  };

  return (
    <MobileTabShell
      subtitle="Voice PA & Message Bank"
      statusText={`${siteName} • ${summary.reviewed}/${summary.total} Reviewed`}
      activeTab={activeTab}
      onSelectTab={onSelectTab}
      onOpenSettings={onOpenSettings}
      lang={lang}
      onToggleLang={onToggleLang}
    >
      <div className="flex flex-col w-full gap-space-md pb-space-lg pt-space-sm">
        <section className="flex flex-col gap-space-sm">
          <h1 className="font-headline-lg-mobile text-headline-lg-mobile text-on-surface tracking-tight">
            Message Review &amp; Bank
          </h1>
          <div className="flex flex-wrap items-center gap-space-sm">
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-secondary-container text-on-secondary-container font-label-sm text-label-sm">
              {summary.pending} Pending Review • {summary.reviewed} Approved
            </span>
          </div>

          <div className="flex items-center gap-space-xs overflow-x-auto py-1">
            {[
              { id: 'all', label: `All (${summary.total})` },
              { id: 'pending', label: `Pending (${summary.pending})` },
              { id: 'reviewed', label: `Approved (${summary.reviewed})` },
            ].map((chip) => (
              <button
                key={chip.id}
                type="button"
                onClick={() => setFilter(chip.id)}
                className={`min-h-[40px] px-4 py-1.5 rounded-full font-label-md text-label-md whitespace-nowrap transition-colors ${
                  filter === chip.id
                    ? 'bg-primary text-on-primary shadow-sm'
                    : 'bg-surface-container-high text-on-surface-variant'
                }`}
              >
                {chip.label}
              </button>
            ))}

            <select
              value={slotFilter}
              onChange={(e) => setSlotFilter(e.target.value)}
              aria-label="Filter by slot"
              className="min-h-[40px] px-3 rounded-full bg-surface-container-high text-on-surface font-label-md text-label-md border-0"
            >
              <option value="">All Slots</option>
              <option value="assembly">assembly</option>
              <option value="sports_pt">sports_pt</option>
              <option value="recess">recess</option>
              <option value="dismissal">dismissal</option>
              <option value="other">other</option>
            </select>
          </div>
        </section>

        {loading ? (
          <div className="p-6 text-center text-on-surface-variant">Loading message bank...</div>
        ) : (
          <section className="flex flex-col gap-space-sm">
            {items.map((item) => {
              const isEditing = editingKey === item.bank_key;
              return (
                <article
                  key={item.bank_key}
                  className="flex flex-col gap-space-sm p-4 rounded-xl bg-surface-container-lowest shadow-sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`px-2.5 py-0.5 rounded-full font-label-sm text-label-sm ${
                          item.reviewed
                            ? 'bg-tertiary-fixed text-on-tertiary-fixed'
                            : 'bg-error-container text-on-error-container'
                        }`}
                      >
                        {item.reviewed ? 'Approved' : 'Pending Review'}
                      </span>
                      <span className="px-2 py-0.5 rounded-md bg-surface-container text-on-surface-variant font-label-sm text-label-sm">
                        {item.slot} • {item.language.toUpperCase()} • {item.tone}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-outline">
                      A{item.aqi_level}/H{item.heat_level}/C{item.cold_level}
                    </span>
                  </div>

                  {isEditing ? (
                    <div className="flex flex-col gap-2">
                      <textarea
                        rows={2}
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        className="w-full p-2.5 rounded-lg bg-surface-container-low border border-primary text-sm"
                      />
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => handleReview(item.bank_key, true, editText)}
                          className="flex-1 min-h-[40px] rounded-lg bg-primary text-on-primary font-label-md text-label-md"
                        >
                          Save &amp; Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingKey(null)}
                          className="px-4 min-h-[40px] rounded-lg bg-surface-container text-on-surface font-label-md text-label-md"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="font-body-sm text-body-sm text-on-surface p-3 rounded-lg bg-surface-container-low">
                      {item.text}
                    </p>
                  )}

                  <div className="flex items-center gap-space-xs">
                    <button
                      type="button"
                      disabled={!item.clip_url}
                      onClick={() => handlePlay(item)}
                      className="min-h-[44px] px-3 py-2 rounded-lg bg-surface-container-high text-on-surface font-label-md text-label-md flex items-center gap-1.5 disabled:opacity-40"
                    >
                      <span className="material-symbols-outlined text-[18px] text-primary">
                        {playingKey === item.bank_key ? 'stop_circle' : 'play_circle'}
                      </span>
                      <span>{playingKey === item.bank_key ? 'Stop' : 'Play WAV'}</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setEditingKey(item.bank_key);
                        setEditText(item.text);
                      }}
                      className="min-h-[44px] px-3 py-2 rounded-lg bg-surface-container text-on-surface-variant font-label-md text-label-md flex items-center gap-1"
                    >
                      <span className="material-symbols-outlined text-[18px]">edit</span>
                      <span>Edit</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => handleReview(item.bank_key, !item.reviewed)}
                      className={`flex-1 min-h-[44px] px-3 py-2 rounded-lg font-label-md text-label-md flex items-center justify-center gap-1.5 ${
                        item.reviewed
                          ? 'bg-surface-container text-on-surface-variant'
                          : 'bg-primary text-on-primary'
                      }`}
                    >
                      <span className="material-symbols-outlined text-[18px]">
                        {item.reviewed ? 'undo' : 'check_circle'}
                      </span>
                      <span>{item.reviewed ? 'Unapprove' : 'Approve'}</span>
                    </button>
                  </div>
                </article>
              );
            })}
          </section>
        )}
      </div>
    </MobileTabShell>
  );
}
