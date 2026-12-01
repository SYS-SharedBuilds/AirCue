import React, { useEffect, useState } from 'react';
import MobileTabShell from '../../components/MobileTabShell.jsx';
import { apiGet, playClipUrl, stopAudio } from '../../utils/api.js';

export default function MobileTimelineScreen({
  lang = 'en',
  onToggleLang,
  activeTab = 'timeline',
  onSelectTab,
  onOpenSettings,
}) {
  const [events, setEvents] = useState([]);
  const [stats, setStats] = useState({ total: 0, spoken: 0, suppressed: 0, max_aqi: 0 });
  const [filter, setFilter] = useState('all'); // 'all' | 'spoken' | 'suppressed'
  const [searchQuery, setSearchQuery] = useState('');
  const [playingId, setPlayingId] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiGet('/api/timeline?limit=100')
      .then((res) => {
        setEvents(res.events || []);
        setStats(res.stats || { total: 0, spoken: 0, suppressed: 0, max_aqi: 0 });
      })
      .catch(() => setEvents([]))
      .finally(() => setLoading(false));
  }, []);

  const filteredEvents = events.filter((ev) => {
    if (filter === 'spoken' && !ev.spoken) return false;
    if (filter === 'suppressed' && !ev.suppressed) return false;
    const q = searchQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      (ev.message_text || '').toLowerCase().includes(q) ||
      (ev.event_kind || '').toLowerCase().includes(q) ||
      (ev.suppression_reason || '').toLowerCase().includes(q) ||
      (ev.slot || '').toLowerCase().includes(q)
    );
  });

  const handlePlay = (ev, idx) => {
    const key = `${ev.clip_id || idx}_${idx}`;
    if (playingId === key) {
      stopAudio();
      setPlayingId(null);
      return;
    }
    if (ev.clip_url) {
      setPlayingId(key);
      playClipUrl(ev.clip_url, () => setPlayingId(null));
    }
  };

  const handleExportCsv = () => {
    const header = 'timestamp,event_kind,level,aqi,spoken,suppressed,suppression_reason,slot,message_text';
    const rows = filteredEvents.map((e) =>
      [
        e.timestamp,
        e.event_kind,
        e.level,
        e.aqi,
        e.spoken,
        e.suppressed,
        e.suppression_reason || '',
        e.slot || '',
        `"${String(e.message_text || '').replace(/"/g, '""')}"`,
      ].join(',')
    );
    const blob = new Blob([[header, ...rows].join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aircue-announcements-${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <MobileTabShell
      subtitle="Timeline & Logs"
      statusText={`${stats.total} Replay / Audit Events`}
      activeTab={activeTab}
      onSelectTab={onSelectTab}
      onOpenSettings={onOpenSettings}
      lang={lang}
      onToggleLang={onToggleLang}
    >
      <div className="flex flex-col w-full pb-8 space-y-space-md pt-space-sm">
        <section className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm">
          <h2 className="font-headline-md text-headline-md text-on-surface">
            Announcement Audit History
          </h2>
          <p className="font-body-sm text-body-sm text-on-surface-variant">
            Loaded from <code className="font-mono text-primary">results/announcements.jsonl</code>
          </p>

          <div className="grid grid-cols-3 gap-space-xs mt-space-sm">
            <div className="bg-surface-container-low rounded-lg p-2.5 text-center">
              <span className="font-label-sm text-label-sm text-on-surface-variant uppercase block">
                Total
              </span>
              <span className="font-headline-sm text-headline-sm text-primary font-bold">
                {stats.total}
              </span>
            </div>
            <div className="bg-surface-container-low rounded-lg p-2.5 text-center">
              <span className="font-label-sm text-label-sm text-on-surface-variant uppercase block">
                Spoken
              </span>
              <span className="font-headline-sm text-headline-sm text-tertiary font-bold">
                {stats.spoken}
              </span>
            </div>
            <div className="bg-surface-container-low rounded-lg p-2.5 text-center">
              <span className="font-label-sm text-label-sm text-on-surface-variant uppercase block">
                Max AQI
              </span>
              <span className="font-headline-sm text-headline-sm text-on-surface font-bold">
                {stats.max_aqi}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-space-xs mt-space-sm">
            <div className="relative flex-1">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-[20px]">
                search
              </span>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search message, kind, reason..."
                className="w-full h-11 pl-9 pr-3 rounded-lg border-0 bg-surface-container text-on-surface font-body-sm"
              />
            </div>
            <button
              type="button"
              onClick={handleExportCsv}
              className="h-11 px-3.5 rounded-lg bg-primary text-on-primary font-label-md text-label-md flex items-center gap-1.5 shrink-0"
            >
              <span className="material-symbols-outlined text-[18px]">file_download</span>
              <span>Export CSV</span>
            </button>
          </div>
        </section>

        <section className="flex items-center gap-1.5 overflow-x-auto">
          {[
            { id: 'all', label: `All (${stats.total})` },
            { id: 'spoken', label: `Spoken (${stats.spoken})` },
            { id: 'suppressed', label: `Suppressed (${stats.suppressed})` },
          ].map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setFilter(f.id)}
              className={`px-3.5 py-1.5 rounded-full font-label-sm text-label-sm shadow-sm ${
                filter === f.id
                  ? 'bg-primary text-on-primary'
                  : 'bg-surface-container-lowest text-on-surface'
              }`}
            >
              {f.label}
            </button>
          ))}
        </section>

        {loading ? (
          <div className="p-6 text-center text-on-surface-variant">Loading timeline...</div>
        ) : (
          <section className="space-y-space-sm">
            {filteredEvents.map((ev, idx) => {
              const key = `${ev.clip_id || idx}_${idx}`;
              return (
                <article
                  key={key}
                  className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-on-surface-variant">
                      {ev.timestamp}
                    </span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full font-label-sm text-label-sm font-semibold uppercase ${
                        ev.spoken
                          ? 'bg-tertiary-container text-on-tertiary'
                          : 'bg-surface-container-high text-on-surface'
                      }`}
                    >
                      {ev.spoken ? 'Spoken' : `Suppressed (${ev.suppression_reason || 'policy'})`}
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    <span className="px-2 py-0.5 rounded bg-surface-container font-label-sm text-label-sm">
                      {ev.event_kind} • Level {ev.level}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-surface-container font-label-sm text-label-sm">
                      AQI {Math.round(ev.aqi || 0)}
                    </span>
                    {ev.slot && (
                      <span className="px-2 py-0.5 rounded bg-secondary-container text-on-secondary-container font-label-sm text-label-sm">
                        {ev.slot}
                      </span>
                    )}
                  </div>

                  <p className="bg-surface-container-low rounded-lg p-3 font-body-sm text-body-sm text-on-surface">
                    {ev.message_text}
                  </p>

                  {ev.clip_url && (
                    <button
                      type="button"
                      onClick={() => handlePlay(ev, idx)}
                      className="px-3 py-1.5 rounded-md bg-primary-container text-on-primary font-label-sm text-label-sm font-semibold flex items-center gap-1.5"
                    >
                      <span className="material-symbols-outlined text-[18px]">
                        {playingId === key ? 'stop' : 'play_arrow'}
                      </span>
                      <span>{playingId === key ? 'Stop' : `Play ${ev.clip_id}.wav`}</span>
                    </button>
                  )}
                </article>
              );
            })}
          </section>
        )}
      </div>
    </MobileTabShell>
  );
}
