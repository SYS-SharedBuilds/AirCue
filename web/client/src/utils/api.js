const API_BASE = '';

export async function apiGet(path) {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) {
    throw new Error(`GET ${path} failed (${res.status})`);
  }
  return res.json();
}

export async function apiPost(path, body = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(`POST ${path} failed (${res.status})`);
  }
  return res.json();
}

let activeAudio = null;

export function stopAudio() {
  if (activeAudio) {
    activeAudio.pause();
    activeAudio.currentTime = 0;
    activeAudio = null;
  }
}

export function playClipUrl(url, onEnded) {
  stopAudio();
  const audio = new Audio(url);
  activeAudio = audio;
  if (onEnded) {
    audio.addEventListener('ended', onEnded, { once: true });
    audio.addEventListener('error', onEnded, { once: true });
  }
  audio.play().catch(() => {
    if (onEnded) onEnded();
  });
  return audio;
}

export function playBase64Audio(base64, onEnded) {
  return playClipUrl(`data:audio/mp3;base64,${base64}`, onEnded);
}

export function playChimeTone(durationMs = 1800) {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;
  const ctx = new AudioCtx();
  const now = ctx.currentTime;
  const freqs = [660, 880];
  freqs.forEach((f, idx) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(f, now + idx * 0.35);
    gain.gain.setValueAtTime(0.001, now + idx * 0.35);
    gain.gain.exponentialRampToValueAtTime(0.18, now + idx * 0.35 + 0.05);
    gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.35 + 0.7);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now + idx * 0.35);
    osc.stop(now + idx * 0.35 + 0.75);
  });
  setTimeout(() => {
    ctx.close().catch(() => {});
  }, durationMs);
}
