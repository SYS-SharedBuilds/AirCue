"""HTTP client for local VoiceStudio TTS/STT service (AGPL-3.0, separate local process).

AirCue communicates with VoiceStudio strictly over its local HTTP API
(OpenAI-compatible /v1/audio/speech, /v1/audio/transcriptions, /v1/audio/voices,
and native /profiles endpoints verified against VoiceStudio v0.5.8).
No VoiceStudio code is copied or vendored into AirCue.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


class VoiceStudioUnavailableError(RuntimeError):
    """Raised when the local VoiceStudio server is unreachable or returns an error."""


@dataclass(frozen=True)
class VoiceStudioStatus:
    """Health and capability summary returned by check_health()."""

    reachable: bool
    base_url: str
    service_version: str | None
    models: list[str]
    voices: list[dict[str, Any]]
    error: str | None = None


def voicestudio_doctor_instructions(base_url: str = "http://127.0.0.1:3900") -> str:
    """Return human-readable instructions for starting VoiceStudio and enabling its local API."""
    return (
        f"VoiceStudio is not reachable at {base_url}.\n"
        "To start VoiceStudio and enable its local HTTP API:\n"
        "  1. Launch VoiceStudio (~/.local/bin/VoiceStudio) or its backend server.\n"
        "  2. Default port is 3900 (override with OMNIVOICE_PORT=<port>).\n"
        "  3. If API auth is enabled, set VOICESTUDIO_TOKEN in .env (never commit .env).\n"
        f"  4. Verify with: curl -s {base_url}/health"
    )


class VoiceStudioClient:
    """Synchronous HTTP client for VoiceStudio's local OpenAI-compatible & native profile API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:3900",
        model: str = "omnivoice",
        voice: str = "default",
        language_map: dict[str, str] | None = None,
        timeout: float = 30.0,
        api_key: str | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.voice = voice
        self.language_map = language_map or {"en": "en", "hi": "hi"}
        self.timeout = timeout
        self._api_key = api_key if api_key is not None else os.environ.get("VOICESTUDIO_TOKEN")

    def _auth_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        headers.update(self._auth_headers())
        return headers

    def check_health(self) -> VoiceStudioStatus:
        """Probe VoiceStudio health, capabilities, installed models, and available voices."""
        try:
            with httpx.Client(timeout=min(self.timeout, 5.0)) as client:
                cap_resp = client.get(
                    f"{self.base_url}/.well-known/voicestudio-speech",
                    headers=self._auth_headers(),
                )
                service_version: str | None = None
                if cap_resp.status_code == 200:
                    service_version = cap_resp.json().get("service_version")

                if not service_version:
                    health_resp = client.get(f"{self.base_url}/health", headers=self._auth_headers())
                    if health_resp.status_code == 200:
                        hdata = health_resp.json()
                        if isinstance(hdata, dict):
                            service_version = hdata.get("version")

                models_resp = client.get(f"{self.base_url}/v1/models", headers=self._headers())
                models: list[str] = []
                if models_resp.status_code == 200:
                    models = [
                        m.get("id", "")
                        for m in models_resp.json().get("data", [])
                        if m.get("id")
                    ]

                voices_resp = client.get(
                    f"{self.base_url}/v1/audio/voices", headers=self._headers()
                )
                voices: list[dict[str, Any]] = []
                if voices_resp.status_code == 200:
                    raw = voices_resp.json()
                    voices = (
                        raw.get("voices", raw.get("data", []))
                        if isinstance(raw, dict)
                        else []
                    )

                return VoiceStudioStatus(
                    reachable=True,
                    base_url=self.base_url,
                    service_version=service_version,
                    models=models,
                    voices=voices,
                )
        except Exception as exc:
            return VoiceStudioStatus(
                reachable=False,
                base_url=self.base_url,
                service_version=None,
                models=[],
                voices=[],
                error=str(exc),
            )

    def synthesize_wav(
        self,
        text: str,
        language: str,
        output_path: str | Path,
        voice: str | None = None,
        speed: float = 1.0,
    ) -> Path:
        """Synthesize speech via POST /v1/audio/speech and write WAV bytes to output_path."""
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        mapped_lang = self.language_map.get(language, language)
        payload = {
            "model": self.model,
            "voice": voice or self.voice,
            "input": text,
            "response_format": "wav",
            "language": mapped_lang,
            "speed": speed,
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/v1/audio/speech",
                    json=payload,
                    headers=self._headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio request failed: {exc}") from exc

        if resp.status_code != 200:
            raise VoiceStudioUnavailableError(
                f"VoiceStudio returned HTTP {resp.status_code}: {resp.text[:200]}"
            )
        out.write_bytes(resp.content)
        return out

    def transcribe_wav(
        self,
        audio_path: str | Path,
        language: str | None = None,
        model: str = "whisper-1",
    ) -> str:
        """Transcribe audio via POST /v1/audio/transcriptions."""
        path = Path(audio_path)
        data: dict[str, str] = {"model": model, "response_format": "json"}
        if language:
            data["language"] = self.language_map.get(language, language)
        try:
            with open(path, "rb") as f, httpx.Client(timeout=self.timeout) as client:
                files = {"file": (path.name, f, "audio/wav")}
                resp = client.post(
                    f"{self.base_url}/v1/audio/transcriptions",
                    data=data,
                    files=files,
                    headers=self._auth_headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio transcription failed: {exc}") from exc

        if resp.status_code != 200:
            raise VoiceStudioUnavailableError(
                f"VoiceStudio transcription HTTP {resp.status_code}: {resp.text[:200]}"
            )
        body = resp.json()
        return str(body.get("text", "")).strip()

    def create_cloned_profile(
        self,
        name: str,
        ref_audio_path: str | Path,
        ref_text: str = "",
        language: str = "Auto",
        engine: str = "omnivoice",
    ) -> dict[str, Any]:
        """Create a cloned voice profile via POST /profiles (kind='clone')."""
        path = Path(ref_audio_path)
        form_data = {
            "name": name.strip(),
            "ref_text": ref_text,
            "language": language,
            "kind": "clone",
            "engine": engine,
        }
        try:
            with open(path, "rb") as f, httpx.Client(timeout=self.timeout) as client:
                files = {"ref_audio": (path.name, f, "audio/wav")}
                resp = client.post(
                    f"{self.base_url}/profiles",
                    data=form_data,
                    files=files,
                    headers=self._auth_headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio profile creation failed: {exc}") from exc

        if resp.status_code not in (200, 201):
            raise VoiceStudioUnavailableError(
                f"VoiceStudio POST /profiles HTTP {resp.status_code}: {resp.text[:200]}"
            )
        return dict(resp.json())

    def record_consent(
        self,
        profile_id: str,
        consent_audio_path: str | Path,
        consent_text: str,
    ) -> dict[str, Any]:
        """Upload spoken consent audio via POST /profiles/{profile_id}/consent."""
        path = Path(consent_audio_path)
        try:
            with open(path, "rb") as f, httpx.Client(timeout=self.timeout) as client:
                files = {"consent_audio": (path.name, f, "audio/wav")}
                resp = client.post(
                    f"{self.base_url}/profiles/{profile_id}/consent",
                    data={"consent_text": consent_text},
                    files=files,
                    headers=self._auth_headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio consent upload failed: {exc}") from exc

        if resp.status_code != 200:
            raise VoiceStudioUnavailableError(
                f"VoiceStudio POST /profiles/{profile_id}/consent HTTP {resp.status_code}: {resp.text[:200]}"
            )
        return dict(resp.json())

    def attest_consent(
        self,
        profile_id: str,
        basis: str = "own_voice",
    ) -> dict[str, Any]:
        """Record consent attestation via POST /profiles/{profile_id}/attestation."""
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/profiles/{profile_id}/attestation",
                    json={"basis": basis},
                    headers=self._headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio attestation failed: {exc}") from exc

        if resp.status_code != 200:
            raise VoiceStudioUnavailableError(
                f"VoiceStudio POST /profiles/{profile_id}/attestation HTTP {resp.status_code}: {resp.text[:200]}"
            )
        return dict(resp.json())

    def get_profile(self, profile_id: str) -> dict[str, Any] | None:
        """Fetch a profile via GET /profiles/{profile_id}; returns None if 404."""
        try:
            with httpx.Client(timeout=min(self.timeout, 10.0)) as client:
                resp = client.get(
                    f"{self.base_url}/profiles/{profile_id}",
                    headers=self._auth_headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio get_profile failed: {exc}") from exc

        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            raise VoiceStudioUnavailableError(
                f"VoiceStudio GET /profiles/{profile_id} HTTP {resp.status_code}: {resp.text[:200]}"
            )
        return dict(resp.json())

    def delete_profile(self, profile_id: str) -> bool:
        """Delete a profile via DELETE /profiles/{profile_id} and verify it is gone."""
        try:
            with httpx.Client(timeout=min(self.timeout, 10.0)) as client:
                resp = client.delete(
                    f"{self.base_url}/profiles/{profile_id}",
                    headers=self._auth_headers(),
                )
        except Exception as exc:
            raise VoiceStudioUnavailableError(f"VoiceStudio delete_profile failed: {exc}") from exc

        if resp.status_code not in (200, 204, 404):
            raise VoiceStudioUnavailableError(
                f"VoiceStudio DELETE /profiles/{profile_id} HTTP {resp.status_code}: {resp.text[:200]}"
            )
        # Verify it is gone
        remaining = self.get_profile(profile_id)
        return remaining is None
