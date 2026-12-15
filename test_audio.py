"""Automated tests for AudioManager and App audio integration (mock audio backend)."""
from __future__ import annotations

import json
import tempfile
import time
import unittest
import wave
from pathlib import Path
from typing import List, Tuple

import customtkinter as ctk

from app import App
from ui.audio import AudioManager, DEFAULT_SOUNDS_DIR, SOUND_FILES
from ui.theme import load_prefs, save_prefs


class _FakeSound:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.volume = 0.0
        self.play_count = 0
        self.stop_count = 0

    def set_volume(self, v: float) -> None:
        self.volume = v

    def play(self) -> None:
        self.play_count += 1

    def stop(self) -> None:
        self.stop_count += 1


class _MockBackend:
    def __init__(self, init_ok: bool = True, fail_init_exc: bool = False) -> None:
        self.init_ok = init_ok
        self.fail_init_exc = fail_init_exc
        self.initialized = False
        self.quit_called = False
        self.stop_all_count = 0
        self.played: List[Tuple[str, float]] = []

    def init(self) -> bool:
        if self.fail_init_exc:
            raise RuntimeError('No audio device available')
        self.initialized = self.init_ok
        return self.init_ok

    def load(self, path: Path) -> _FakeSound:
        return _FakeSound(path)

    def play(self, sound: _FakeSound, volume: float) -> None:
        sound.set_volume(volume)
        sound.stop()
        sound.play()
        self.played.append((sound.path.stem, volume))

    def stop_all(self) -> None:
        self.stop_all_count += 1

    def quit(self) -> None:
        self.quit_called = True
        self.initialized = False


def _pump(root: ctk.CTk, predicate, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        root.update()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError('Timeout waiting for UI condition.')


class AudioAssetsTests(unittest.TestCase):
    def test_all_wav_assets_and_license_exist_and_valid(self):
        self.assertTrue((DEFAULT_SOUNDS_DIR / 'LICENSES.md').is_file())
        for cue, fname in SOUND_FILES.items():
            path = DEFAULT_SOUNDS_DIR / fname
            self.assertTrue(path.is_file(), f'Missing sound asset for {cue}: {fname}')
            with wave.open(str(path), 'rb') as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 44100)
                self.assertGreater(wf.getnframes(), 0)


class AudioManagerTests(unittest.TestCase):
    def test_preload_play_mute_and_volume(self):
        backend = _MockBackend()
        am = AudioManager(sounds_dir=DEFAULT_SOUNDS_DIR, enabled=True, volume=0.28, backend=backend)
        self.assertTrue(am.available)
        self.assertEqual(am.loaded_cues, len(SOUND_FILES))

        self.assertTrue(am.play('click', debounce_ms=0))
        self.assertEqual(backend.played[-1], ('click', 0.28))

        # Mute stops playback and blocks further plays
        am.set_enabled(False)
        self.assertGreaterEqual(backend.stop_all_count, 1)
        self.assertFalse(am.play('click', debounce_ms=0))

        # Volume 0 silences playback
        am.set_enabled(True)
        am.set_volume(0.0)
        self.assertFalse(am.play('click', debounce_ms=0))

        # Volume clamping
        am.set_volume(1.8)
        self.assertEqual(am.volume, 1.0)
        am.set_volume(-0.5)
        self.assertEqual(am.volume, 0.0)

        am.shutdown()
        self.assertTrue(backend.quit_called)
        self.assertFalse(am.available)
        self.assertFalse(am.play('click', debounce_ms=0))

    def test_debounce_prevents_spam(self):
        backend = _MockBackend()
        am = AudioManager(sounds_dir=DEFAULT_SOUNDS_DIR, enabled=True, volume=0.3, backend=backend)
        self.assertTrue(am.play('hover', debounce_ms=200))
        self.assertFalse(am.play('hover', debounce_ms=200))
        self.assertEqual(len(backend.played), 1)
        am.shutdown()

    def test_missing_files_graceful_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = _MockBackend()
            am = AudioManager(sounds_dir=Path(tmp), enabled=True, volume=0.3, backend=backend)
            self.assertTrue(am.available)
            self.assertEqual(am.loaded_cues, 0)
            self.assertFalse(am.play('click'))
            am.shutdown()

    def test_unavailable_audio_device_graceful_fallback(self):
        for backend in (_MockBackend(init_ok=False), _MockBackend(fail_init_exc=True)):
            am = AudioManager(sounds_dir=DEFAULT_SOUNDS_DIR, enabled=True, volume=0.3, backend=backend)
            self.assertFalse(am.available)
            self.assertFalse(am.play('startup'))
            am.stop_all()
            am.shutdown()

    def test_audio_prefs_persistence_no_sensitive_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'prefs.json'
            save_prefs('dark', True, p, sound_enabled=False, sound_volume=0.45)
            loaded = load_prefs(p)
            self.assertEqual(loaded['sound_enabled'], False)
            self.assertAlmostEqual(float(loaded['sound_volume']), 0.45, places=3)
            raw = json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(set(raw.keys()), {'theme', 'reduce_motion', 'sound_enabled', 'sound_volume'})


class AppAudioIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.prefs = self.folder / 'prefs.json'
        self.backend = _MockBackend()
        self.audio = AudioManager(sounds_dir=DEFAULT_SOUNDS_DIR, enabled=True, volume=0.28, backend=self.backend)
        self.root = ctk.CTk()
        self.root.withdraw()
        self.app = App(
            self.root,
            vault_path=self.folder / 'vault',
            prefs_path=self.prefs,
            audio_manager=self.audio,
        )
        self.app.reduce_motion = True
        self.root.update()

    def tearDown(self):
        try:
            if self.root.winfo_exists():
                self.app.close()
        except Exception:
            pass
        self.tmp.cleanup()

    def test_auth_success_failure_lock_and_no_keystroke_audio(self):
        pw = 'Demo-Kelompok5!2026'
        self.backend.played.clear()

        # Typing password characters must NOT emit sound cues
        self.app.pw_field.set('short')
        self.app.confirm_field.set('short')
        self.root.update()
        self.assertEqual(self.backend.played, [])

        # Invalid submit plays access_denied, never unlock_success
        self.app._submit_auth()
        self.root.update()
        cues = [c for c, _v in self.backend.played]
        self.assertIn('access_denied', cues)
        self.assertNotIn('unlock_success', cues)

        # Valid setup plays unlock_success and transition
        self.backend.played.clear()
        self.app.pw_field.set(pw)
        self.app.confirm_field.set(pw)
        self.app._submit_auth()
        _pump(self.root, lambda: self.app.vault.unlocked and self.app.table is not None and not self.app.is_busy)
        cues = [c for c, _v in self.backend.played]
        self.assertIn('unlock_success', cues)
        self.assertIn('transition', cues)

        # Manual lock stops active audio and plays vault_lock
        self.backend.played.clear()
        stops_before = self.backend.stop_all_count
        self.app.lock()
        self.root.update()
        self.assertGreater(self.backend.stop_all_count, stops_before)
        self.assertIn('vault_lock', [c for c, _v in self.backend.played])

        # Re-unlock then trigger auto-lock -> plays auto_lock
        self.app.pw_field.set(pw)
        self.app._submit_auth()
        _pump(self.root, lambda: self.app.vault.unlocked and self.app.table is not None and not self.app.is_busy)
        self.backend.played.clear()
        self.app.last_activity -= 301
        self.app.timeout()
        self.root.update()
        self.assertFalse(self.app.vault.unlocked)
        self.assertIn('auto_lock', [c for c, _v in self.backend.played])

        # Verify password never stored in prefs
        self.app.set_sound_volume(0.35)
        self.assertNotIn(pw, self.prefs.read_text(encoding='utf-8'))

        # Closing shuts down audio cleanly
        self.app.close()
        self.assertTrue(self.backend.quit_called)


if __name__ == '__main__':
    unittest.main(verbosity=2)
