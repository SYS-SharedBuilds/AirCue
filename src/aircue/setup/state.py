"""Persisted first-boot setup wizard state machine and PIN authentication."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SETUP_STEPS: tuple[str, ...] = (
    "device",
    "site",
    "pin",
    "voice_choice",
    "voice_enroll",
    "voice_test",
    "done",
)

MAX_PIN_FAILURES = 5
LOCKOUT_SECONDS = 300.0


class PinLockedOutError(RuntimeError):
    """Raised when admin PIN verification is temporarily locked out after repeated failures."""

    def __init__(self, retry_after_s: float) -> None:
        self.retry_after_s = max(0.0, retry_after_s)
        super().__init__(f"Admin PIN locked out. Retry in {int(self.retry_after_s)}s.")


def hash_pin(pin: str, salt: str | None = None) -> str:
    """Hash an admin PIN using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    clean = pin.strip()
    if not clean.isdigit() or not (4 <= len(clean) <= 8):
        raise ValueError("Admin PIN must be 4 to 8 digits.")
    salt_hex = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", clean.encode("utf-8"), salt_hex.encode("utf-8"), 120_000)
    return f"{salt_hex}:{digest.hex()}"


def verify_pin_hash(pin: str, stored_hash: str) -> bool:
    """Constant-time verification of a candidate PIN against a stored salt:hash string."""
    if ":" not in stored_hash:
        return False
    salt_hex, expected_hex = stored_hash.split(":", 1)
    try:
        candidate = hash_pin(pin, salt=salt_hex)
    except ValueError:
        return False
    _, candidate_hex = candidate.split(":", 1)
    return hmac.compare_digest(candidate_hex, expected_hex)


@dataclass
class SetupState:
    """Serializable state of the first-run setup wizard."""

    current_step: str = "device"
    completed_steps: list[str] = field(default_factory=list)
    completed: bool = False
    device_id: str = "aircue-hub-01"
    pin_hash: str | None = None
    failed_pin_attempts: int = 0
    locked_until_epoch: float = 0.0
    voice_choice: str = "builtin"  # 'clone' | 'builtin' | 'design'
    active_voice_id: str | None = None
    updated_at: float = field(default_factory=time.time)

    @property
    def has_pin(self) -> bool:
        return bool(self.pin_hash)

    @property
    def wizard_open(self) -> bool:
        return not (self.completed and self.has_pin)


class SetupStore:
    """JSON-backed persistence for SetupState with PIN rate-limiting and lockout."""

    def __init__(self, state_path: str | Path = "data/setup/state.json") -> None:
        self.state_path = Path(state_path)

    def load(self) -> SetupState:
        """Load SetupState from disk, or return a fresh default state."""
        if not self.state_path.exists():
            return SetupState()
        with open(self.state_path, encoding="utf-8") as f:
            raw: dict[str, Any] = json.load(f)
        return SetupState(
            current_step=str(raw.get("current_step", "device")),
            completed_steps=list(raw.get("completed_steps", [])),
            completed=bool(raw.get("completed", False)),
            device_id=str(raw.get("device_id", "aircue-hub-01")),
            pin_hash=raw.get("pin_hash"),
            failed_pin_attempts=int(raw.get("failed_pin_attempts", 0)),
            locked_until_epoch=float(raw.get("locked_until_epoch", 0.0)),
            voice_choice=str(raw.get("voice_choice", "builtin")),
            active_voice_id=raw.get("active_voice_id"),
            updated_at=float(raw.get("updated_at", time.time())),
        )

    def save(self, state: SetupState) -> SetupState:
        """Persist SetupState to disk."""
        state.updated_at = time.time()
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_path, "w", encoding="utf-8") as f:
            json.dump(asdict(state), f, indent=2)
        return state

    def advance_step(self, step: str, data: dict[str, Any] | None = None) -> SetupState:
        """Mark a wizard step complete and advance to the next step."""
        if step not in SETUP_STEPS:
            raise ValueError(f"Invalid setup step: {step}")
        state = self.load()
        if not state.wizard_open:
            raise PermissionError("Setup wizard is already completed and locked.")
        if step not in state.completed_steps:
            state.completed_steps.append(step)

        if data:
            if "device_id" in data and data["device_id"]:
                state.device_id = str(data["device_id"])
            if "voice_choice" in data and data["voice_choice"] in ("clone", "builtin", "design"):
                state.voice_choice = str(data["voice_choice"])
            if "active_voice_id" in data:
                state.active_voice_id = data["active_voice_id"]

        idx = SETUP_STEPS.index(step)
        if step == "done":
            if not state.has_pin:
                raise ValueError("Cannot complete setup before setting an admin PIN.")
            state.completed = True
            state.current_step = "done"
        else:
            next_idx = min(idx + 1, len(SETUP_STEPS) - 1)
            # Skip voice_enroll if user did not choose 'clone'
            if SETUP_STEPS[next_idx] == "voice_enroll" and state.voice_choice != "clone":
                next_idx = SETUP_STEPS.index("voice_test")
            state.current_step = SETUP_STEPS[next_idx]

        return self.save(state)

    def set_pin(self, pin: str, current_pin: str | None = None, now: float | None = None) -> SetupState:
        """Set initial admin PIN (while wizard is open) or rotate PIN (requires current_pin)."""
        state = self.load()
        if not state.wizard_open:
            if not current_pin or not self.verify_pin(current_pin, now=now):
                raise PermissionError("Valid current admin PIN required to change PIN.")
        state.pin_hash = hash_pin(pin)
        state.failed_pin_attempts = 0
        state.locked_until_epoch = 0.0
        if "pin" not in state.completed_steps:
            state.completed_steps.append("pin")
        if state.current_step == "pin":
            state.current_step = "voice_choice"
        return self.save(state)

    def verify_pin(self, pin: str, now: float | None = None) -> bool:
        """Verify admin PIN with rate-limiting and lockout after MAX_PIN_FAILURES."""
        ts = now if now is not None else time.time()
        state = self.load()
        if not state.pin_hash:
            return False
        if state.locked_until_epoch > ts:
            raise PinLockedOutError(state.locked_until_epoch - ts)

        if verify_pin_hash(pin, state.pin_hash):
            if state.failed_pin_attempts > 0 or state.locked_until_epoch > 0:
                state.failed_pin_attempts = 0
                state.locked_until_epoch = 0.0
                self.save(state)
            return True

        state.failed_pin_attempts += 1
        if state.failed_pin_attempts >= MAX_PIN_FAILURES:
            state.locked_until_epoch = ts + LOCKOUT_SECONDS
        self.save(state)
        if state.locked_until_epoch > ts:
            raise PinLockedOutError(LOCKOUT_SECONDS)
        return False
