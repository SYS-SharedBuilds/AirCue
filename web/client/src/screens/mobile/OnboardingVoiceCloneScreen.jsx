import React, { useEffect, useRef, useState } from 'react';
import MobileHeader from '../../components/MobileHeader.jsx';
import { apiGet, playClipUrl, stopAudio } from '../../utils/api.js';

export default function OnboardingVoiceCloneScreen({
  lang = 'en',
  onToggleLang,
  onBack,
  onContinue,
}) {
  const [prompts, setPrompts] = useState([]);
  const [activeIdx, setActiveIdx] = useState(0);
  const [recording, setRecording] = useState(false);
  const [recordedUrl, setRecordedUrl] = useState(null);
  const [micError, setMicError] = useState('');
  const [elapsed, setElapsed] = useState(0);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);

  useEffect(() => {
    apiGet('/api/bank?limit=3')
      .then((res) => setPrompts(res.items || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!recording) return undefined;
    const id = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(id);
  }, [recording]);

  const startRecording = async () => {
    setMicError('');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
        const url = URL.createObjectURL(blob);
        setRecordedUrl(url);
        stream.getTracks().forEach((t) => t.stop());
      };
      mediaRecorderRef.current = mr;
      setElapsed(0);
      mr.start();
      setRecording(true);
    } catch (err) {
      setMicError(err?.message || 'Microphone access denied by browser.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  const activePrompt = prompts[activeIdx];

  return (
    <div className="bg-surface text-on-surface font-body-md text-body-md flex flex-col min-h-screen">
      <MobileHeader title="Voice Sample Recorder" lang={lang} onToggleLang={onToggleLang} />

      <main className="flex flex-col relative w-full max-w-md mx-auto px-margin-mobile pt-16 pb-safe bg-surface flex-1">
        <div className="flex flex-col w-full pb-10 pt-2 gap-5">
          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={onBack}
              className="w-12 h-12 rounded-xl bg-surface-container-high text-on-surface flex items-center justify-center"
            >
              <span className="material-symbols-outlined text-[24px]">arrow_back</span>
            </button>
            <span className="font-label-sm text-label-sm text-primary uppercase">
              Step 3b • Browser Mic Recorder
            </span>
            <div className="w-12" />
          </div>

          <section className="rounded-2xl bg-surface-container-lowest p-5 shadow-md space-y-4">
            <div className="grid grid-cols-3 gap-2 p-1 rounded-xl bg-surface-container">
              {[0, 1, 2].map((i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => setActiveIdx(i)}
                  className={`py-2 rounded-lg font-label-sm text-label-sm ${
                    activeIdx === i
                      ? 'bg-primary text-on-primary font-bold'
                      : 'text-on-surface-variant'
                  }`}
                >
                  Script {i + 1}
                </button>
              ))}
            </div>

            <div className="rounded-xl bg-inverse-surface text-inverse-on-surface p-5">
              <div className="flex items-center justify-between mb-2">
                <span className="font-label-sm text-[10px] uppercase text-inverse-primary font-bold">
                  Read Aloud ({activePrompt?.bank_key || 'Prompt'})
                </span>
                <span className="font-mono text-xs">0:{elapsed < 10 ? `0${elapsed}` : elapsed}</span>
              </div>
              <p className="font-body-lg text-body-lg leading-relaxed">
                {activePrompt?.text || 'Loading prompt from data/message_bank.jsonl...'}
              </p>
            </div>

            {micError && (
              <div className="p-3 rounded-xl bg-error-container text-on-error-container text-sm">
                {micError}
              </div>
            )}

            <div className="flex flex-col items-center gap-3 py-2">
              <button
                type="button"
                onClick={recording ? stopRecording : startRecording}
                className={`w-16 h-16 rounded-full flex items-center justify-center shadow-lg ${
                  recording ? 'bg-error text-on-error' : 'bg-primary text-on-primary'
                }`}
              >
                <span className="material-symbols-outlined text-[32px]">
                  {recording ? 'stop' : 'mic'}
                </span>
              </button>
              <span className="font-label-md text-label-md text-on-surface-variant">
                {recording ? `Recording (${elapsed}s)... tap to stop` : 'Tap to record via browser mic'}
              </span>
            </div>

            {recordedUrl && (
              <div className="p-3 rounded-xl bg-surface-container-low flex items-center justify-between">
                <span className="font-label-md text-label-md text-on-surface">
                  Recorded sample ready
                </span>
                <button
                  type="button"
                  onClick={() => {
                    stopAudio();
                    playClipUrl(recordedUrl);
                  }}
                  className="px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md text-label-md"
                >
                  Play Recording
                </button>
              </div>
            )}
          </section>

          <button
            type="button"
            onClick={onContinue}
            className="w-full h-[52px] rounded-xl bg-primary text-on-primary font-headline-sm text-[16px] flex items-center justify-center gap-2 shadow-md"
          >
            <span>Proceed to Audio Test</span>
            <span className="material-symbols-outlined text-[20px]">arrow_forward</span>
          </button>
        </div>
      </main>
    </div>
  );
}
