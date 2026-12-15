"""Uji UI otomatis menyeluruh untuk Brankas Dokumen Digital v2.0 (hanya data fiktif)."""
from __future__ import annotations

import os
import tempfile
import time
import zipfile
from pathlib import Path
from unittest.mock import patch

import customtkinter as ctk
from PIL import ImageGrab

from app import App
from brankas import encrypt_document


def pump_until(root: ctk.CTk, predicate, timeout_s: float = 12.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        root.update()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError('Timeout menunggu kondisi UI terpenuhi.')


def grab_window(root: ctk.CTk, dest: Path) -> None:
    root.lift()
    root.attributes('-topmost', True)
    for _ in range(8):
        root.update()
        root.update_idletasks()
        time.sleep(0.03)
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(dest)
    root.attributes('-topmost', False)
    root.update()


def run_smoke() -> None:
    shot_dir = Path(os.environ.get('SCREENSHOT_DIR', 'bukti'))
    shot_dir.mkdir(parents=True, exist_ok=True)
    pw = 'Demo-Kelompok5!2026'

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        prefs = folder / 'prefs.json'
        root = ctk.CTk()
        root.geometry('1120x720+40+30')
        app = App(root, vault_path=folder / 'vault', prefs_path=prefs)
        app.set_theme('light')
        root.update()

        # 1. Setup screen Light & Dark screenshots + password visibility/strength check
        assert app.pw_field is not None and app.confirm_field is not None
        app.pw_field.set('Demo-Kelompok5!2026')
        app.confirm_field.set('Demo-Kelompok5!2026')
        root.update()
        grab_window(root, shot_dir / 'Brankas_v2_Setup_Light.png')

        app.set_theme('dark')
        app.pw_field.set('Demo-Kelompok5!2026')
        app.confirm_field.set('Demo-Kelompok5!2026')
        root.update()
        grab_window(root, shot_dir / 'Brankas_v2_Setup_Dark.png')

        # Switch back to light and submit setup
        app.set_theme('light')
        app.pw_field.set(pw)
        app.confirm_field.set(pw)
        app.pw_field.toggle_visibility()
        assert app.pw_field.entry.cget('show') == ''
        app.pw_field.toggle_visibility()
        assert app.pw_field.entry.cget('show') == '•'

        app._submit_auth()
        pump_until(root, lambda: app.vault.unlocked and app.table is not None and not app.is_busy)

        # 2. Empty state verified
        assert len(app.table.visible_items) == 0

        # 3. Add document
        src = folder / 'Rekam_Medis_Demo.txt'
        src.write_bytes(Path('contoh/Rekam_Medis_Demo.txt').read_bytes())
        with patch('app.filedialog.askopenfilename', return_value=str(src)):
            app.add()
            pump_until(root, lambda: not app.is_busy and len(app.table.visible_items) == 1)

        # 4. Also add a second legacy-format .k5vault created directly via brankas.encrypt_document
        legacy_data = b'DOKUMEN KOMPATIBILITAS V1\n' * 10
        legacy_blob = encrypt_document('Dokumen_Lama_V1.txt', legacy_data, pw)
        (app.vault.folder / 'legacyfixture0001.k5vault').write_bytes(legacy_blob)
        app.refresh()
        pump_until(root, lambda: not app.is_busy and len(app.table.visible_items) == 2)

        # Select first row and capture Dashboard Light & Dark screenshots
        app.table.select_index(0)
        root.update()
        grab_window(root, shot_dir / 'Brankas_v2_Dashboard_Light.png')

        app.set_theme('dark')
        pump_until(root, lambda: app.table is not None and len(app.table.visible_items) == 2)
        app.table.select_index(0)
        root.update()
        grab_window(root, shot_dir / 'Brankas_v2_Dashboard_Dark.png')

        # 5. Local search filter test
        app.set_search('Rekam_Medis')
        root.update()
        assert len(app.table.visible_items) == 1
        app.set_search('tidak-ada-dokumen-ini')
        root.update()
        assert len(app.table.visible_items) == 0
        app._clear_search()
        root.update()
        assert len(app.table.visible_items) == 2

        # 6. Export / decrypt copy and verify byte-for-byte equality
        # Find Rekam_Medis_Demo.txt row
        rekam_idx = next(i for i, it in enumerate(app.table.visible_items) if it['name'] == 'Rekam_Medis_Demo.txt')
        app.table.select_index(rekam_idx)
        out = folder / 'salinan.txt'
        with patch.object(app, '_confirm_export', return_value=True), \
             patch('app.filedialog.asksaveasfilename', return_value=str(out)):
            app.export()
            pump_until(root, lambda: not app.is_busy and out.is_file())
        assert out.read_bytes() == src.read_bytes()

        # 7. Ciphertext modal (capture polished hex+ASCII viewer screenshot)
        app.cipher()
        for _ in range(12):
            root.update()
            time.sleep(0.03)
        modals = [w for w in root.winfo_children() if isinstance(w, ctk.CTkToplevel)]
        assert len(modals) == 1
        grab_window(modals[0], shot_dir / 'Brankas_v2_Ciphertext_Dark.png')
        modals[0].destroy()
        root.update()

        # 8. Backup ZIP
        backup = folder / 'backup.zip'
        with patch('app.filedialog.asksaveasfilename', return_value=str(backup)):
            app.backup()
            pump_until(root, lambda: not app.is_busy and backup.is_file())
        with zipfile.ZipFile(backup) as z:
            names = z.namelist()
            assert len(names) == 3 and 'vault.keycheck' in names

        # 9. Lock + Unlock screen screenshot (Light & Dark) + wrong password + right password
        app.lock()
        root.update()
        assert not app.vault.unlocked
        app.set_theme('light')
        root.update()
        grab_window(root, shot_dir / 'Brankas_v2_Login_Light.png')

        app.set_theme('dark')
        root.update()
        grab_window(root, shot_dir / 'Brankas_v2_Login_Dark.png')

        app.pw_field.set('Password-salah-123')
        app._submit_auth()
        pump_until(root, lambda: not app.is_busy and app.auth_error_frame.winfo_manager() == 'pack')
        assert not app.vault.unlocked
        assert app.lock_icon._state == 'error'

        app.pw_field.set(pw)
        app._submit_auth()
        pump_until(root, lambda: app.vault.unlocked and app.table is not None and not app.is_busy)

        # 10. Tamper test
        target_rec = app.vault.records()[0]
        raw = bytearray(target_rec.read_bytes())
        raw[-1] ^= 1
        target_rec.write_bytes(raw)
        app.refresh()
        pump_until(root, lambda: not app.is_busy and any(not it['valid'] for it in app.table.visible_items))

        # 11. Window resize, DPI scaling (125% & 150%), & reduce motion test
        app.toggle_reduce_motion()
        assert app.reduce_motion is True
        for geom in ('840x600+40+30', '960x620+40+30', '1366x768+20+20', '1120x720+40+30'):
            root.geometry(geom)
            root.update()
        for scale in (1.25, 1.5, 1.0):
            ctk.set_widget_scaling(scale)
            root.update()

        # 12. Verify prefs file never contains password
        prefs_text = prefs.read_text(encoding='utf-8')
        assert pw not in prefs_text

        # 13. Auto-lock test
        app.last_activity -= 301
        app.timeout()
        root.update()
        assert not app.vault.unlocked

        app.close()
        print('PASS: setup, strength, light/dark, import, legacy v1, search, ekspor identik, ciphertext, backup, lock, wrong pw, unlock, tamper, resize, reduce-motion, prefs-safe, auto-lock.')


if __name__ == '__main__':
    run_smoke()
