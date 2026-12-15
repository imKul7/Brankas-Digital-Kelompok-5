"""Centralized, non-blocking AudioManager for Brankas Dokumen Digital v2.0."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

DEFAULT_SOUNDS_DIR = Path(__file__).resolve().parent.parent / 'assets' / 'sounds'

SOUND_FILES: Dict[str, str] = {
    'startup': 'startup.wav',
    'hover': 'hover.wav',
    'click': 'click.wav',
    'transition': 'transition.wav',
    'focus': 'focus.wav',
    'unlock_success': 'unlock_success.wav',
    'access_denied': 'access_denied.wav',
    'encryption_start': 'encryption_start.wav',
    'encryption_success': 'encryption_success.wav',
    'decryption_success': 'decryption_success.wav',
    'ciphertext_open': 'ciphertext_open.wav',
    'vault_lock': 'vault_lock.wav',
    'auto_lock': 'auto_lock.wav',
    'backup_success': 'backup_success.wav',
    'theme_switch': 'theme_switch.wav',
    'notification_success': 'notification_success.wav',
    'notification_warning': 'notification_warning.wav',
    'notification_error': 'notification_error.wav',
}

DEFAULT_DEBOUNCE_MS: Dict[str, int] = {
    'hover': 95,
    'click': 55,
    'focus': 110,
}


class _PygameMixerBackend:
    """Thin wrapper around pygame.mixer with graceful fallback."""

    def __init__(self) -> None:
        self._mixer: Any = None

    def init(self) -> bool:
        os.environ.setdefault('PYGAME_HIDE_SUPPORT_PROMPT', '1')
        try:
            import pygame.mixer as mixer  # type: ignore[import-untyped]
            if not mixer.get_init():
                mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            mixer.set_num_channels(8)
            self._mixer = mixer
            return True
        except Exception:
            self._mixer = None
            return False

    def load(self, path: Path) -> Any:
        if self._mixer is None:
            return None
        return self._mixer.Sound(str(path))

    def play(self, sound: Any, volume: float) -> None:
        sound.set_volume(volume)
        sound.stop()
        sound.play()

    def stop_all(self) -> None:
        if self._mixer is not None:
            try:
                self._mixer.stop()
            except Exception:
                pass

    def quit(self) -> None:
        if self._mixer is not None:
            try:
                self._mixer.stop()
                self._mixer.quit()
            except Exception:
                pass
            self._mixer = None


class AudioManager:
    """Centralized cyber-UI sound effect manager with debounce, volume, and graceful fallback."""

    def __init__(
        self,
        sounds_dir: Optional[Path] = None,
        enabled: bool = True,
        volume: float = 0.28,
        backend: Optional[Any] = None,
    ) -> None:
        self._sounds_dir = Path(sounds_dir) if sounds_dir is not None else DEFAULT_SOUNDS_DIR
        self._enabled = bool(enabled)
        self._volume = self._clamp_volume(volume)
        self._backend = backend if backend is not None else _PygameMixerBackend()
        self._available = False
        self._closed = False
        self._sounds: Dict[str, Any] = {}
        self._last_played: Dict[str, float] = {}

        self._initialize()

    @staticmethod
    def _clamp_volume(value: float) -> float:
        try:
            v = float(value)
        except (TypeError, ValueError):
            return 0.28
        return max(0.0, min(1.0, v))

    def _initialize(self) -> None:
        try:
            self._available = bool(self._backend.init())
        except Exception:
            self._available = False
        if self._available:
            self.preload()

    def preload(self) -> int:
        """Preload available WAV assets into memory. Missing files are skipped safely."""
        if not self._available or self._closed:
            return 0
        loaded = 0
        for cue, filename in SOUND_FILES.items():
            path = self._sounds_dir / filename
            if not path.is_file():
                continue
            try:
                snd = self._backend.load(path)
                if snd is not None:
                    self._sounds[cue] = snd
                    loaded += 1
            except Exception:
                continue
        return loaded

    @property
    def available(self) -> bool:
        return self._available and not self._closed

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def volume(self) -> float:
        return self._volume

    @property
    def loaded_cues(self) -> int:
        return len(self._sounds)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if not self._enabled:
            self.stop_all()

    def set_volume(self, volume: float) -> None:
        self._volume = self._clamp_volume(volume)
        if self._volume <= 0.0:
            self.stop_all()

    def play(self, cue: str, debounce_ms: Optional[int] = None) -> bool:
        """Play a preloaded sound cue non-blocking. Returns True if playback started."""
        if self._closed or not self._available or not self._enabled or self._volume <= 0.0:
            return False
        sound = self._sounds.get(cue)
        if sound is None:
            return False

        now = time.monotonic()
        min_gap_s = (
            DEFAULT_DEBOUNCE_MS.get(cue, 40) if debounce_ms is None else max(0, int(debounce_ms))
        ) / 1000.0
        last = self._last_played.get(cue, 0.0)
        if min_gap_s > 0.0 and (now - last) < min_gap_s:
            return False

        self._last_played[cue] = now
        try:
            self._backend.play(sound, self._volume)
            return True
        except Exception:
            return False

    def stop_all(self) -> None:
        if self._available and not self._closed:
            try:
                self._backend.stop_all()
            except Exception:
                pass

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._sounds.clear()
        self._last_played.clear()
        if self._available:
            try:
                self._backend.quit()
            except Exception:
                pass
        self._available = False
