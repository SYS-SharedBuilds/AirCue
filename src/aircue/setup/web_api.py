"""FastAPI backend for the AirCue first-run setup wizard, voice enrollment, and PWA."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

import yaml
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from aircue.audio.clips import plan_voice_rerender
from aircue.audio.voicestudio import VoiceStudioClient, voicestudio_doctor_instructions
from aircue.setup.state import PinLockedOutError, SetupStore
from aircue.voice import (
    CLIP_2_PROMPT_EN,
    CLIP_3_PROMPT_HI,
    CONSENT_SENTENCE_EN,
    CONSENT_SENTENCE_HI,
    CONSENT_TEXT_VERSION,
    ConsentValidationError,
    VoiceEnrollmentError,
    VoiceRegistry,
    create_consent_record,
)


class StepRequest(BaseModel):
    step: str
    data: dict[str, Any] | None = None


class PinSetRequest(BaseModel):
    pin: str
    current_pin: str | None = None


class PinVerifyRequest(BaseModel):
    pin: str


class ActivateVoiceRequest(BaseModel):
    en_voice: str | None = None
    hi_voice: str | None = None


class DisclosureRequest(BaseModel):
    enabled: bool


def create_app(
    *,
    setup_store: SetupStore | None = None,
    voice_registry: VoiceRegistry | None = None,
    vs_client: VoiceStudioClient | None = None,
    config_path: str | Path = "configs/aircue.yaml",
    bank_path: str | Path = "data/message_bank.jsonl",
    clips_dir: str | Path = "clips",
    timeline_path: str | Path = "results/announcements.jsonl",
) -> FastAPI:
    """Build and configure the AirCue FastAPI application."""
    store = setup_store or SetupStore()
    registry = voice_registry or VoiceRegistry(clips_dir=clips_dir)
    vs = vs_client or VoiceStudioClient()
    cfg_file = Path(config_path)
    bank_file = Path(bank_path)
    clips_path = Path(clips_dir)
    ann_file = Path(timeline_path)

    app = FastAPI(title="AirCue Setup & Voice API", version="0.2.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _require_pin_if_locked(x_aircue_pin: str | None) -> None:
        state = store.load()
        if state.wizard_open:
            return
        if not x_aircue_pin:
            raise HTTPException(status_code=401, detail="Admin PIN required in X-AirCue-Pin header.")
        try:
            ok = store.verify_pin(x_aircue_pin)
        except PinLockedOutError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=401, detail="Invalid Admin PIN.")

    # ── Setup Wizard ──────────────────────────────────────────────────────
    @app.get("/api/setup/state")
    def get_setup_state() -> dict[str, Any]:
        st = store.load()
        return {
            "current_step": st.current_step,
            "completed_steps": st.completed_steps,
            "completed": st.completed,
            "has_pin": st.has_pin,
            "wizard_open": st.wizard_open,
            "device_id": st.device_id,
            "voice_choice": st.voice_choice,
            "active_voice_id": st.active_voice_id,
        }

    @app.post("/api/setup/step")
    def advance_setup_step(req: StepRequest) -> dict[str, Any]:
        try:
            st = store.advance_step(req.step, req.data)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "current_step": st.current_step,
            "completed_steps": st.completed_steps,
            "completed": st.completed,
            "wizard_open": st.wizard_open,
        }

    @app.post("/api/setup/pin")
    def set_setup_pin(req: PinSetRequest) -> dict[str, Any]:
        try:
            st = store.set_pin(req.pin, current_pin=req.current_pin)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"has_pin": st.has_pin, "current_step": st.current_step}

    @app.post("/api/setup/verify-pin")
    def verify_setup_pin(req: PinVerifyRequest) -> dict[str, Any]:
        try:
            ok = store.verify_pin(req.pin)
        except PinLockedOutError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=401, detail="Invalid Admin PIN.")
        return {"verified": True}

    # ── Voice Enrollment & Registry ───────────────────────────────────────
    @app.get("/api/voice/prompts")
    def get_voice_prompts() -> dict[str, Any]:
        return {
            "consent_text_version": CONSENT_TEXT_VERSION,
            "consent_en": CONSENT_SENTENCE_EN,
            "consent_hi": CONSENT_SENTENCE_HI,
            "clip2_en": CLIP_2_PROMPT_EN,
            "clip3_hi": CLIP_3_PROMPT_HI,
        }

    @app.get("/api/voice/list")
    def list_voices(x_aircue_pin: str | None = Header(default=None)) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        return registry.list_voices()

    @app.post("/api/voice/enroll")
    async def enroll_voice_endpoint(
        speaker_name: str = Form(...),
        explicit_checkbox: bool = Form(False),
        adult_own_voice_confirmed: bool = Form(False),
        is_minor: bool = Form(False),
        is_third_party: bool = Form(False),
        device_id: str = Form("aircue-hub-01"),
        clip1: UploadFile = File(...),
        clip2: UploadFile = File(...),
        clip3: UploadFile | None = File(None),
        x_aircue_pin: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        try:
            consent = create_consent_record(
                speaker_name=speaker_name,
                device_id=device_id,
                explicit_checkbox=explicit_checkbox,
                adult_own_voice_confirmed=adult_own_voice_confirmed,
                is_minor=is_minor,
                is_third_party=is_third_party,
            )
        except ConsentValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        with tempfile.TemporaryDirectory() as tmpdir:
            tdir = Path(tmpdir)
            p1 = tdir / (clip1.filename or "clip1.wav")
            p1.write_bytes(await clip1.read())
            p2 = tdir / (clip2.filename or "clip2.wav")
            p2.write_bytes(await clip2.read())
            p3: Path | None = None
            if clip3 is not None:
                p3 = tdir / (clip3.filename or "clip3.wav")
                p3.write_bytes(await clip3.read())

            try:
                entry = registry.enroll_voice(
                    consent=consent,
                    clip1_consent_path=p1,
                    clip2_en_path=p2,
                    clip3_hi_path=p3,
                    client=vs,
                )
            except VoiceEnrollmentError as exc:
                raise HTTPException(
                    status_code=422,
                    detail={"message": str(exc), "details": exc.details},
                ) from exc

        return {"voice": entry.to_dict()}

    @app.post("/api/voice/{voice_id}/test")
    def test_voice_endpoint(
        voice_id: str,
        x_aircue_pin: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        try:
            return registry.test_voice(voice_id, client=vs)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/voice/{voice_id}/activate")
    def activate_voice_endpoint(
        voice_id: str,
        req: ActivateVoiceRequest | None = None,
        x_aircue_pin: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        body = req or ActivateVoiceRequest()
        try:
            reg = registry.activate_voice(
                voice_id, en_voice=body.en_voice, hi_voice=body.hi_voice
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        plan = plan_voice_rerender(bank_file, require_reviewed=True)
        return {"registry": reg, "rerender_plan": plan}

    @app.post("/api/voice/disclosure")
    def set_disclosure_endpoint(
        req: DisclosureRequest,
        x_aircue_pin: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        return registry.set_disclosure(req.enabled)

    @app.delete("/api/voice/{voice_id}")
    def delete_voice_endpoint(
        voice_id: str,
        x_aircue_pin: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        try:
            return registry.delete_voice(voice_id, client=vs)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/voice/audit")
    def get_voice_audit(
        limit: int = 50,
        x_aircue_pin: str | None = Header(default=None),
    ) -> dict[str, Any]:
        _require_pin_if_locked(x_aircue_pin)
        return {"events": registry.read_audit_log(limit=limit)}

    # ── Config, Diagnostics, Bank & Timeline ──────────────────────────────
    @app.get("/api/config")
    def get_config_endpoint() -> dict[str, Any]:
        if not cfg_file.exists():
            return {"config": {}}
        with open(cfg_file, encoding="utf-8") as f:
            return {"config": yaml.safe_load(f) or {}}

    @app.get("/api/diagnostics")
    def get_diagnostics_endpoint() -> dict[str, Any]:
        vs_status = vs.check_health()
        return {
            "voicestudio": {
                "reachable": vs_status.reachable,
                "base_url": vs_status.base_url,
                "service_version": vs_status.service_version,
                "models": vs_status.models,
                "voices": vs_status.voices,
                "error": vs_status.error,
                "doctor": voicestudio_doctor_instructions(vs_status.base_url)
                if not vs_status.reachable
                else None,
            },
            "has_openrouter_key": bool(os.environ.get("OPENROUTER_API_KEY")),
            "has_openaq_key": bool(os.environ.get("OPENAQ_API_KEY")),
            "setup_wizard_open": store.load().wizard_open,
        }

    @app.get("/api/timeline")
    def get_timeline_endpoint(limit: int = 100) -> dict[str, Any]:
        if not ann_file.exists():
            return {"events": []}
        rows: list[dict[str, Any]] = []
        with open(ann_file, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rows.append(json.loads(line))
        rows.reverse()
        return {"events": rows[:limit]}

    if clips_path.exists():
        app.mount("/clips", StaticFiles(directory=str(clips_path)), name="clips")

    dist_dir = Path("web/client/dist")
    if dist_dir.exists():
        app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="pwa")

    return app
