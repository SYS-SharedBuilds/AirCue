import React, { useEffect, useState } from 'react';
import MobileTabShell from '../../components/MobileTabShell.jsx';
import { apiGet, apiPost } from '../../utils/api.js';

export default function MobileBenchmarkScreen({
  lang = 'en',
  onToggleLang,
  activeTab = 'voice_studio',
  onSelectTab,
  onOpenSettings,
}) {
  const [data, setData] = useState(null);
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadBenchmark = async () => {
    setLoading(true);
    try {
      const res = await apiGet('/api/benchmark');
      setData(res);
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBenchmark();
  }, []);

  const handleRunMock = async () => {
    setRunning(true);
    try {
      const res = await apiPost('/api/benchmark/run', { mock: true });
      setData(res);
    } finally {
      setRunning(false);
    }
  };

  const handleDownloadJson = () => {
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aircue-benchmark-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const leaderboard = data?.leaderboard || [];
  const samples = data?.samples || [];

  return (
    <MobileTabShell
      subtitle="LLM Benchmark"
      statusText={data ? `${data.total_records} Benchmark Rows` : 'Loading Benchmark...'}
      activeTab={activeTab}
      onSelectTab={onSelectTab}
      onOpenSettings={onOpenSettings}
      lang={lang}
      onToggleLang={onToggleLang}
    >
      <div className="flex flex-col w-full gap-space-md pt-space-sm">
        <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
          <div className="flex items-start justify-between gap-space-sm">
            <div className="flex flex-col min-w-0">
              <h1 className="font-headline-sm text-headline-sm text-on-surface">
                Advisory LLM Benchmark
              </h1>
              <p className="font-body-sm text-body-sm text-on-surface-variant mt-0.5">
                Live data from <code className="font-mono text-primary">results/raw/latest_run.jsonl</code>
              </p>
            </div>
            <button
              type="button"
              disabled={running}
              onClick={handleRunMock}
              className="shrink-0 min-h-[44px] px-3.5 rounded-lg bg-primary-container text-on-primary font-label-md text-label-md flex items-center gap-1.5 shadow-sm"
            >
              <span className={`material-symbols-outlined text-[18px] ${running ? 'animate-spin' : ''}`}>
                {running ? 'refresh' : 'play_arrow'}
              </span>
              <span>{running ? 'Running...' : 'Run Mock Suite'}</span>
            </button>
          </div>
        </div>

        {loading ? (
          <div className="p-6 text-center text-on-surface-variant">Loading benchmark results...</div>
        ) : (
          <>
            {/* Leaderboard Table */}
            <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm">
              <h2 className="font-headline-sm text-headline-sm text-on-surface mb-3">
                Model Leaderboard
              </h2>
              <div className="overflow-x-auto -mx-space-md px-space-md">
                <table className="w-full min-w-[480px] text-left border-collapse">
                  <thead>
                    <tr className="bg-surface-container text-on-surface-variant font-label-sm text-label-sm">
                      <th className="py-2 px-3 rounded-l-lg">Model</th>
                      <th className="py-2 px-2 text-right">T1 Pass</th>
                      <th className="py-2 px-2 text-right">T2 Speak</th>
                      <th className="py-2 px-2 text-right">T2 Level</th>
                      <th className="py-2 px-2 text-right">p95 (s)</th>
                      <th className="py-2 px-3 rounded-r-lg text-right">Runs</th>
                    </tr>
                  </thead>
                  <tbody className="font-body-sm text-body-sm">
                    {leaderboard.map((row) => (
                      <tr key={row.model} className="hover:bg-surface-container-low">
                        <td className="py-2.5 px-3 font-mono text-xs font-semibold text-on-surface">
                          {row.model}
                        </td>
                        <td className="py-2.5 px-2 text-right font-mono">{row.t1_pass_rate}%</td>
                        <td className="py-2.5 px-2 text-right font-mono">{row.t2_speak_acc}%</td>
                        <td className="py-2.5 px-2 text-right font-mono">{row.t2_level_acc}%</td>
                        <td className="py-2.5 px-2 text-right font-mono">{row.p95_latency_s}s</td>
                        <td className="py-2.5 px-3 text-right font-mono">{row.total_runs}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Sample Outputs */}
            <div className="rounded-xl bg-surface-container-lowest p-space-md shadow-sm space-y-2.5">
              <div className="flex items-center justify-between">
                <h2 className="font-headline-sm text-headline-sm text-on-surface">
                  Recent Evaluation Samples
                </h2>
                <button
                  type="button"
                  onClick={handleDownloadJson}
                  className="px-3 py-1.5 rounded-lg bg-surface-container-high text-primary font-label-sm text-label-sm flex items-center gap-1"
                >
                  <span className="material-symbols-outlined text-[16px]">download</span>
                  <span>Export JSON</span>
                </button>
              </div>
              {samples.slice(0, 5).map((s, idx) => (
                <div
                  key={`${s.scenario_id || idx}_${idx}`}
                  className="p-3 rounded-lg bg-surface-container-low text-xs space-y-1"
                >
                  <div className="flex justify-between font-mono text-on-surface-variant">
                    <span>
                      {s.model} • {s.scenario_id}
                    </span>
                    <span className={s.passed_all_rules ? 'text-tertiary font-bold' : 'text-error'}>
                      {s.passed_all_rules ? 'PASS' : 'CHECK'} ({s.latency_s}s)
                    </span>
                  </div>
                  {s.generated_text && (
                    <p className="text-on-surface font-body-sm">{s.generated_text}</p>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </MobileTabShell>
  );
}
