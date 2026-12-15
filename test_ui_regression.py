"""UI regression tests for Brankas Dokumen Digital v2.0 (fictitious temp data only)."""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import customtkinter as ctk

from app import App
from brankas import Vault, encrypt_document
from ui.theme import estimate_password_strength, lerp_hex, load_prefs, save_prefs


def _pump(root: ctk.CTk, predicate, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        root.update()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError('Timeout waiting for UI condition.')


class UILogicTests(unittest.TestCase):
    def test_password_strength_estimation(self):
        self.assertEqual(estimate_password_strength('')['score'], 0)
        self.assertEqual(estimate_password_strength('abc')['score'], 1)
        self.assertEqual(estimate_password_strength('abcdefghijk')['score'], 2)
        strong = estimate_password_strength('Demo-Kelompok5!2026')
        self.assertGreaterEqual(strong['score'], 4)
        self.assertIn('Estimasi:', str(strong['label']))

    def test_lerp_hex_bounds(self):
        self.assertEqual(lerp_hex('#000000', '#ffffff', 0.0), '#000000')
        self.assertEqual(lerp_hex('#000000', '#ffffff', 1.0), '#ffffff')

    def test_prefs_persistence_only_non_sensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'prefs.json'
            save_prefs('dark', True, p)
            loaded = load_prefs(p)
            self.assertEqual(loaded['theme'], 'dark')
            self.assertEqual(loaded['reduce_motion'], True)
            raw = json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(set(raw.keys()), {'theme', 'reduce_motion', 'sound_enabled', 'sound_volume'})


class AppRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.prefs = self.folder / 'prefs.json'
        self.root = ctk.CTk()
        self.root.withdraw()
        self.app = App(self.root, vault_path=self.folder / 'vault', prefs_path=self.prefs)
        self.app.reduce_motion = True
        self.root.update()

    def tearDown(self):
        try:
            if self.root.winfo_exists():
                self.app.close()
        except Exception:
            pass
        self.tmp.cleanup()

    def test_setup_validation_and_unlock_flow(self):
        pw = 'Demo-Kelompok5!2026'
        # Short password rejected inline
        self.app.pw_field.set('short')
        self.app.confirm_field.set('short')
        self.app._submit_auth()
        self.root.update()
        self.assertFalse(self.app.vault.unlocked)
        self.assertEqual(self.app.auth_error_frame.winfo_manager(), 'pack')
        self.assertIn('minimal 12 karakter', self.app.auth_error_label.cget('text'))

        # Mismatched confirm rejected inline
        self.app.pw_field.set(pw)
        self.app.confirm_field.set(pw + 'x')
        self.app._submit_auth()
        self.root.update()
        self.assertFalse(self.app.vault.unlocked)

        # Valid setup succeeds
        self.app.confirm_field.set(pw)
        self.app._submit_auth()
        _pump(self.root, lambda: self.app.vault.unlocked and self.app.table is not None and not self.app.is_busy)
        self.assertEqual(len(self.app.table.visible_items), 0)

    def test_legacy_v1_vault_compatibility_and_lock_invalidation(self):
        pw = 'Legacy-Kelompok5!2026'
        legacy_dir = self.folder / 'legacy_vault'
        v = Vault(legacy_dir)
        v.setup(pw)
        blob = encrypt_document('Surat_Lama.txt', b'Isi rahasia v1', pw)
        (legacy_dir / 'aaaa1111bbbb2222.k5vault').write_bytes(blob)
        v.lock()

        self.app.close()
        self.root = ctk.CTk()
        self.root.withdraw()
        self.app = App(self.root, vault_path=legacy_dir, prefs_path=self.prefs)
        self.app.reduce_motion = True
        self.root.update()

        self.app.pw_field.set(pw)
        self.app._submit_auth()
        _pump(self.root, lambda: self.app.vault.unlocked and self.app.table is not None and not self.app.is_busy)

        self.assertEqual(len(self.app.table.visible_items), 1)
        self.assertEqual(self.app.table.visible_items[0]['name'], 'Surat_Lama.txt')
        self.assertTrue(self.app.table.visible_items[0]['valid'])

        # Theme toggle preserves unlocked session and items
        self.app.toggle_theme()
        self.root.update()
        self.assertEqual(self.app.theme_mode, 'dark')
        self.assertTrue(self.app.vault.unlocked)
        self.assertEqual(len(self.app.table.visible_items), 1)

        # Locking immediately increments session generation and clears cache
        prev_gen = self.app._session_gen
        self.app.lock()
        self.root.update()
        self.assertFalse(self.app.vault.unlocked)
        self.assertGreater(self.app._session_gen, prev_gen)


if __name__ == '__main__':
    unittest.main(verbosity=2)
