"""Brankas Dokumen Digital Kelompok 5 — Premium Secure Workspace v2.0."""
from __future__ import annotations

import os
import queue
import tempfile
import threading
import time
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog
from typing import Dict, List, Optional

import customtkinter as ctk

from brankas import HEADER, MAX_BLOB, Vault, VaultError, atomic_write, read_bounded
from ui.audio import AudioManager
from ui.components import (
    AudioControlPill,
    CiphertextModal,
    ConfirmExportDialog,
    DocumentTable,
    PasswordField,
    StatCard,
    ThemeToggleButton,
)
from ui.motion import (
    AmbientBackdrop,
    AnimatedLockIcon,
    TimerRegistry,
    ToastManager,
    VaultBrandLogo,
)
from ui.theme import (
    FONT_UI,
    estimate_password_strength,
    get_palette,
    load_prefs,
    save_prefs,
)

BASE = Path(__file__).resolve().parent
AUTO_LOCK_SECONDS = 300


class App:
    """Main desktop application controller for Brankas Dokumen Digital v2.0."""

    def __init__(
        self,
        root: tk.Tk | ctk.CTk,
        vault_path: Optional[Path | str] = None,
        prefs_path: Optional[Path] = None,
        audio_manager: Optional[AudioManager] = None,
    ) -> None:
        self.root = root
        self.vault = Vault(vault_path or BASE / 'brankas')
        self._prefs_path = prefs_path
        prefs = load_prefs(prefs_path)
        self.theme_mode: str = str(prefs.get('theme', 'light'))
        self.reduce_motion: bool = bool(prefs.get('reduce_motion', False))
        self.sound_enabled: bool = bool(prefs.get('sound_enabled', True))
        self.sound_volume: float = float(prefs.get('sound_volume', 0.28))
        self.palette: Dict[str, str] = get_palette(self.theme_mode)
        self.audio: AudioManager = audio_manager if audio_manager is not None else AudioManager(
            enabled=self.sound_enabled,
            volume=self.sound_volume,
        )

        ctk.set_appearance_mode(self.theme_mode)
        ctk.set_default_color_theme('blue')

        self.root.title('Brankas Dokumen Digital | Kelompok 5')
        self.root.geometry('1120x720')
        self.root.minsize(840, 600)
        self.root.configure(bg=self.palette['bg'])
        self.root.protocol('WM_DELETE_WINDOW', self.close)

        self._timers = TimerRegistry(self.root)
        self._toast = ToastManager(self.root, self._timers)
        self._toast.configure(self.palette, self.reduce_motion)

        self._session_gen: int = 0
        self._ui_queue: queue.Queue = queue.Queue()
        self._queue_tid: Optional[str] = None
        self._busy: bool = False
        self._records_cache: List[Dict[str, object]] = []
        self._search_var = tk.StringVar()
        self._auto_lock_tid: Optional[str] = None
        self.last_activity: float = time.monotonic()

        # References populated per view
        self.table: Optional[DocumentTable] = None
        self.lock_icon: Optional[AnimatedLockIcon] = None
        self.pw_field: Optional[PasswordField] = None
        self.confirm_field: Optional[PasswordField] = None
        self.auth_error_frame: Optional[ctk.CTkFrame] = None
        self.auth_error_label: Optional[ctk.CTkLabel] = None
        self.auth_submit_btn: Optional[ctk.CTkButton] = None
        self.auth_loader: Optional[ctk.CTkProgressBar] = None
        self.auth_status_lbl: Optional[ctk.CTkLabel] = None
        self.strength_bar: Optional[ctk.CTkProgressBar] = None
        self.strength_lbl: Optional[ctk.CTkLabel] = None
        self.strength_checks: List[ctk.CTkLabel] = []
        self.stat_total: Optional[StatCard] = None
        self.stat_valid: Optional[StatCard] = None
        self.stat_bad: Optional[StatCard] = None
        self.stat_state: Optional[StatCard] = None
        self.action_buttons: List[ctk.CTkButton] = []
        self.status_footer_lbl: Optional[ctk.CTkLabel] = None

        self.root.bind_all('<KeyPress>', self.activity, add='+')
        self.root.bind_all('<ButtonPress>', self.activity, add='+')
        self._schedule_timeout()
        self._schedule_queue_poll()
        self.screen_lock()
        self._timers.after(140, lambda: self.audio.play('startup'))

    # ------------------------------------------------------------------
    # Lifecycle, activity & auto-lock
    # ------------------------------------------------------------------
    def activity(self, _event=None) -> None:
        self.last_activity = time.monotonic()

    def _schedule_timeout(self) -> None:
        if self._auto_lock_tid:
            try:
                self.root.after_cancel(self._auto_lock_tid)
            except tk.TclError:
                pass
        self._auto_lock_tid = self.root.after(10000, self.timeout)

    def timeout(self) -> None:
        self._auto_lock_tid = None
        if self.vault.unlocked and time.monotonic() - self.last_activity > AUTO_LOCK_SECONDS:
            self.lock(reason='Brankas dikunci otomatis karena tidak ada aktivitas.', auto=True)
        try:
            if self.root.winfo_exists():
                self._schedule_timeout()
        except tk.TclError:
            pass

    def _schedule_queue_poll(self) -> None:
        if self._queue_tid:
            try:
                self.root.after_cancel(self._queue_tid)
            except tk.TclError:
                pass
        self._queue_tid = self.root.after(20, self._drain_ui_queue)

    def _post_ui(self, gen: int, fn) -> None:
        """Thread-safe handoff from background worker to main UI thread."""
        self._ui_queue.put((gen, fn))

    def _drain_ui_queue(self) -> None:
        self._queue_tid = None
        try:
            while True:
                gen, fn = self._ui_queue.get_nowait()
                if gen == self._session_gen and self.root.winfo_exists():
                    fn()
        except queue.Empty:
            pass
        except tk.TclError:
            return
        try:
            if self.root.winfo_exists():
                self._schedule_queue_poll()
        except tk.TclError:
            pass

    def close(self) -> None:
        self._session_gen += 1
        self._timers.cancel_all()
        if self._queue_tid:
            try:
                self.root.after_cancel(self._queue_tid)
            except tk.TclError:
                pass
            self._queue_tid = None
        if self._auto_lock_tid:
            try:
                self.root.after_cancel(self._auto_lock_tid)
            except tk.TclError:
                pass
            self._auto_lock_tid = None
        self._toast.clear()
        self.audio.shutdown()
        self.vault.lock()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    @property
    def is_busy(self) -> bool:
        return self._busy

    # ------------------------------------------------------------------
    # Theme & motion toggles
    # ------------------------------------------------------------------
    def _save_all_prefs(self) -> None:
        save_prefs(
            self.theme_mode,
            self.reduce_motion,
            self._prefs_path,
            sound_enabled=self.sound_enabled,
            sound_volume=self.sound_volume,
        )

    def _notify(
        self,
        title: str,
        message: str = '',
        kind: str = 'info',
        duration_ms: int = 3800,
        sound_cue: Optional[str] = None,
        silent: bool = False,
    ) -> None:
        """Show toast notification with at most one coordinated sound cue."""
        self._toast.show(title, message, kind=kind, duration_ms=duration_ms)
        if silent:
            return
        if sound_cue:
            self.audio.play(sound_cue)
        elif kind == 'success':
            self.audio.play('notification_success')
        elif kind == 'warning':
            self.audio.play('notification_warning')
        elif kind == 'error':
            self.audio.play('notification_error')

    def toggle_sound(self) -> None:
        self.sound_enabled = not self.sound_enabled
        if self.sound_enabled and self.sound_volume <= 0.0:
            self.sound_volume = 0.28
            self.audio.set_volume(self.sound_volume)
        self.audio.set_enabled(self.sound_enabled)
        self._save_all_prefs()
        if self.sound_enabled:
            self.audio.play('theme_switch')
        if self.vault.unlocked:
            self.dashboard(use_cache=True)
        else:
            self.screen_lock()

    def set_sound_volume(self, volume: float) -> None:
        v = max(0.0, min(1.0, float(volume)))
        self.sound_volume = v
        self.sound_enabled = v > 0.0
        self.audio.set_volume(v)
        self.audio.set_enabled(self.sound_enabled)
        self._save_all_prefs()

    def toggle_theme(self) -> None:
        self.set_theme('dark' if self.theme_mode == 'light' else 'light')

    def set_theme(self, mode: str) -> None:
        new_mode = 'dark' if mode == 'dark' else 'light'
        if new_mode == self.theme_mode:
            return
        self.theme_mode = new_mode
        self.palette = get_palette(self.theme_mode)
        ctk.set_appearance_mode(self.theme_mode)
        self._save_all_prefs()
        self._toast.configure(self.palette, self.reduce_motion)
        self.root.configure(bg=self.palette['bg'])
        self.audio.play('theme_switch')
        if self.vault.unlocked:
            self.dashboard(use_cache=True)
        else:
            self.screen_lock()

    def toggle_reduce_motion(self) -> None:
        self.reduce_motion = not self.reduce_motion
        self._save_all_prefs()
        self._toast.configure(self.palette, self.reduce_motion)
        self.audio.play('theme_switch')
        if self.lock_icon is not None and self.lock_icon.winfo_exists():
            self.lock_icon.set_reduce_motion(self.reduce_motion)
        if self.vault.unlocked:
            self.dashboard(use_cache=True)
        else:
            self.screen_lock()
        label = 'Animasi dikurangi aktif' if self.reduce_motion else 'Animasi halus aktif'
        self._notify('Preferensi Gerak', label, kind='info', duration_ms=2200, silent=True)

    # ------------------------------------------------------------------
    # Shared shell (header + footer)
    # ------------------------------------------------------------------
    def _clear_shell(self) -> None:
        self._timers.cancel_all()
        self._toast.clear()
        self.table = None
        self.lock_icon = None
        self.pw_field = None
        self.confirm_field = None
        self.action_buttons = []
        for child in self.root.winfo_children():
            child.destroy()

    def _build_shell(self) -> ctk.CTkFrame:
        self._clear_shell()
        p = self.palette
        self.root.configure(bg=p['bg'])

        # Minimalist top header
        header = ctk.CTkFrame(self.root, fg_color=p['header_bg'], corner_radius=0, height=64)
        header.pack(fill='x', side='top')
        header.pack_propagate(False)

        left = ctk.CTkFrame(header, fg_color='transparent')
        left.pack(side='left', padx=24, pady=10)

        brand_mark = VaultBrandLogo(left, p, size=40)
        brand_mark.pack(side='left', padx=(0, 12))

        titles = ctk.CTkFrame(left, fg_color='transparent')
        titles.pack(side='left')
        ctk.CTkLabel(
            titles,
            text='BRANKAS DOKUMEN DIGITAL',
            text_color=p['header_fg'],
            font=(FONT_UI, 14, 'bold'),
            anchor='w',
        ).pack(anchor='w')
        ctk.CTkLabel(
            titles,
            text='Kelompok 5  •  AES-256-GCM + Argon2id',
            text_color=p['header_muted'],
            font=(FONT_UI, 10),
            anchor='w',
        ).pack(anchor='w')

        right = ctk.CTkFrame(header, fg_color='transparent')
        right.pack(side='right', padx=24)

        # Live vault state pill (icon + text, never color alone)
        unlocked = self.vault.unlocked
        pill_fg = p['success_bg'] if unlocked else p['header_pill_bg']
        pill_txt = p['success'] if unlocked else p['header_muted']
        pill_label = '●  Terbuka' if unlocked else '○  Terkunci'
        ctk.CTkLabel(
            right,
            text=pill_label,
            fg_color=pill_fg,
            text_color=pill_txt,
            corner_radius=999,
            font=(FONT_UI, 11, 'bold'),
            padx=12,
            pady=4,
        ).pack(side='left', padx=(0, 10))

        AudioControlPill(
            right,
            palette=p,
            enabled=self.sound_enabled,
            volume=self.sound_volume,
            on_toggle=self.toggle_sound,
            on_volume=self.set_sound_volume,
        ).pack(side='left', padx=(0, 8))

        motion_text = 'Gerak: Minimal' if self.reduce_motion else 'Gerak: Halus'
        ctk.CTkButton(
            right,
            text=motion_text,
            height=32,
            width=112,
            corner_radius=8,
            fg_color=p['header_btn_bg'],
            hover_color=p['header_btn_hover'],
            text_color=p['header_fg'],
            font=(FONT_UI, 11),
            command=self.toggle_reduce_motion,
        ).pack(side='left', padx=(0, 8))

        ThemeToggleButton(
            right,
            palette=p,
            mode=self.theme_mode,
            command=self.toggle_theme,
        ).pack(side='left')

        # Footer (edge-to-edge background, inner padding for labels)
        footer = ctk.CTkFrame(self.root, fg_color=p['bg'], corner_radius=0, height=36)
        footer.pack(fill='x', side='bottom')
        footer.pack_propagate(False)

        self.status_footer_lbl = ctk.CTkLabel(
            footer,
            text='AES-256-GCM  •  Argon2id  •  Penyimpanan lokal  •  Kunci otomatis 5 menit',
            text_color=p['muted'],
            font=(FONT_UI, 10),
        )
        self.status_footer_lbl.pack(side='left', padx=(24, 0), pady=6)

        ctk.CTkLabel(
            footer,
            text='Premium Secure Workspace v2.0',
            text_color=p['muted'],
            font=(FONT_UI, 10),
        ).pack(side='right', padx=(0, 24), pady=6)

        body = ctk.CTkFrame(self.root, fg_color=p['bg'], corner_radius=0)
        body.pack(fill='both', expand=True)
        return body

    # ------------------------------------------------------------------
    # Authentication screen (Setup / Unlock)
    # ------------------------------------------------------------------
    def screen_lock(self) -> None:
        self._records_cache.clear()
        self._busy = False
        body = self._build_shell()
        p = self.palette
        setup = not self.vault.initialized

        # Subtle ambient lighting backdrop behind auth card (zero CPU loop)
        backdrop = AmbientBackdrop(body, p, reduce_motion=self.reduce_motion)
        backdrop.place(relx=0.0, rely=0.0, relwidth=1.0, relheight=1.0)

        card = ctk.CTkFrame(
            body,
            fg_color=p['surface'],
            border_color=p['border'],
            border_width=1,
            corner_radius=16,
            width=476,
        )
        card.place(relx=0.5, rely=0.5, anchor='center')

        inner = ctk.CTkFrame(card, fg_color='transparent', width=412)
        inner.pack(padx=30, pady=22)

        # Lock icon + title header
        icon_row = ctk.CTkFrame(inner, fg_color='transparent')
        icon_row.pack(fill='x', pady=(0, 14))

        self.lock_icon = AnimatedLockIcon(
            icon_row,
            palette=p,
            timers=self._timers,
            size=60,
            reduce_motion=self.reduce_motion,
        )
        self.lock_icon.pack(side='left', padx=(0, 16))

        heading_col = ctk.CTkFrame(icon_row, fg_color='transparent')
        heading_col.pack(side='left', fill='x', expand=True)

        ctk.CTkLabel(
            heading_col,
            text='Buat Brankas Baru' if setup else 'Buka Brankas',
            text_color=p['ink'],
            font=(FONT_UI, 21, 'bold'),
            anchor='w',
        ).pack(anchor='w')

        sub = (
            'Tetapkan master password untuk mengenkripsi seluruh dokumen.'
            if setup
            else 'Masukkan master password untuk mengakses dokumen terenkripsi.'
        )
        ctk.CTkLabel(
            heading_col,
            text=sub,
            text_color=p['muted'],
            font=(FONT_UI, 11),
            anchor='w',
            justify='left',
            wraplength=330,
        ).pack(anchor='w', pady=(3, 0))

        # Inline error banner (hidden until needed)
        self.auth_error_frame = ctk.CTkFrame(
            inner,
            fg_color=p['danger_bg'],
            border_color=p['danger_border'],
            border_width=1,
            corner_radius=9,
        )
        self.auth_error_label = ctk.CTkLabel(
            self.auth_error_frame,
            text='',
            text_color=p['danger'],
            font=(FONT_UI, 11, 'bold'),
            anchor='w',
            justify='left',
            wraplength=375,
        )
        self.auth_error_label.pack(fill='x', padx=12, pady=8)

        # Master password field
        ctk.CTkLabel(
            inner,
            text='Master Password',
            text_color=p['ink'],
            font=(FONT_UI, 11, 'bold'),
            anchor='w',
        ).pack(anchor='w', pady=(4, 5))

        self.pw_field = PasswordField(
            inner,
            palette=p,
            timers=self._timers,
            placeholder='Minimal 12 karakter' if setup else 'Masukkan master password',
            reduce_motion=self.reduce_motion,
            on_change=(self._on_setup_password_change if setup else self._clear_auth_error),
            on_submit=self._submit_auth,
            on_focus=lambda: self.audio.play('focus'),
        )
        self.pw_field.pack(fill='x', pady=(0, 10))

        # Strength meter & confirmation on setup
        self.confirm_field = None
        self.strength_bar = None
        self.strength_lbl = None
        self.strength_checks = []

        if setup:
            meter_box = ctk.CTkFrame(inner, fg_color=p['surface_alt'], corner_radius=10, border_width=1, border_color=p['border'])
            meter_box.pack(fill='x', pady=(0, 12))

            m_head = ctk.CTkFrame(meter_box, fg_color='transparent')
            m_head.pack(fill='x', padx=12, pady=(8, 4))
            ctk.CTkLabel(
                m_head,
                text='Estimasi kekuatan',
                text_color=p['muted'],
                font=(FONT_UI, 10, 'bold'),
            ).pack(side='left')
            self.strength_lbl = ctk.CTkLabel(
                m_head,
                text='Belum diisi',
                text_color=p['muted'],
                font=(FONT_UI, 10, 'bold'),
            )
            self.strength_lbl.pack(side='right')

            self.strength_bar = ctk.CTkProgressBar(
                meter_box,
                height=6,
                corner_radius=3,
                fg_color=p['border'],
                progress_color=p['muted'],
            )
            self.strength_bar.set(0.0)
            self.strength_bar.pack(fill='x', padx=12, pady=(0, 6))

            checks_row = ctk.CTkFrame(meter_box, fg_color='transparent')
            checks_row.pack(fill='x', padx=12, pady=(0, 8))
            for idx, (lbl, _ok) in enumerate(estimate_password_strength('')['checks']):  # type: ignore[index]
                c = ctk.CTkLabel(
                    checks_row,
                    text=f'○ {lbl}',
                    text_color=p['muted'],
                    font=(FONT_UI, 10),
                    anchor='w',
                )
                c.grid(row=idx // 2, column=idx % 2, sticky='w', padx=(0, 14), pady=1)
                self.strength_checks.append(c)

            ctk.CTkLabel(
                inner,
                text='Konfirmasi Master Password',
                text_color=p['ink'],
                font=(FONT_UI, 11, 'bold'),
                anchor='w',
            ).pack(anchor='w', pady=(2, 5))

            self.confirm_field = PasswordField(
                inner,
                palette=p,
                timers=self._timers,
                placeholder='Ulangi master password',
                reduce_motion=self.reduce_motion,
                on_change=self._on_setup_password_change,
                on_submit=self._submit_auth,
                on_focus=lambda: self.audio.play('focus'),
            )
            self.confirm_field.pack(fill='x', pady=(0, 12))

        # Contextual loading bar (indeterminate, shown during Argon2id verification)
        self.auth_loader = ctk.CTkProgressBar(
            inner,
            height=5,
            mode='indeterminate',
            fg_color=p['border'],
            progress_color=p['primary'],
        )
        self.auth_status_lbl = ctk.CTkLabel(
            inner,
            text='',
            text_color=p['muted'],
            font=(FONT_UI, 10),
            anchor='w',
        )

        # Primary CTA button
        self.auth_submit_btn = ctk.CTkButton(
            inner,
            text='Buat Brankas' if setup else 'Buka Brankas',
            height=44,
            corner_radius=10,
            fg_color=p['primary'],
            hover_color=p['primary_hover'],
            text_color=p['primary_fg'],
            font=(FONT_UI, 13, 'bold'),
            command=self._submit_auth,
        )
        self.auth_submit_btn.pack(fill='x', pady=(6, 12))

        note = (
            'Minimal 12 karakter. Simpan password baik-baik — tidak ada fitur reset. Indikator kekuatan bersifat estimasi.'
            if setup
            else 'Dokumen tidak dapat didekripsi tanpa master password yang benar.'
        )
        ctk.CTkLabel(
            inner,
            text=note,
            text_color=p['muted'],
            font=(FONT_UI, 10),
            anchor='w',
            justify='left',
            wraplength=406,
        ).pack(anchor='w')

        self._timers.after(25, lambda: self.pw_field.focus_input() if self.pw_field and self.pw_field.winfo_exists() else None)

    def _clear_auth_error(self, _value: str = '') -> None:
        if self.auth_error_frame is not None and self.auth_error_frame.winfo_manager() == 'pack':
            self.auth_error_frame.pack_forget()
        if self.pw_field is not None:
            self.pw_field.set_error(False)
        if self.confirm_field is not None:
            self.confirm_field.set_error(False)
        if self.lock_icon is not None and self.lock_icon._state == 'error':
            self.lock_icon.set_state('locked')

    def _show_auth_error(self, message: str, confirm_only: bool = False) -> None:
        if self.auth_error_frame is None or self.auth_error_label is None:
            return
        self.auth_error_label.configure(text=f'✕  {message}')
        if self.auth_error_frame.winfo_manager() != 'pack':
            self.auth_error_frame.pack(fill='x', pady=(0, 10), before=self.pw_field.master.winfo_children()[2])
        if self.pw_field is not None and not confirm_only:
            self.pw_field.set_error(True)
        if self.confirm_field is not None and confirm_only:
            self.confirm_field.set_error(True)
        if self.lock_icon is not None:
            self.lock_icon.set_state('error')

    def _on_setup_password_change(self, _value: str = '') -> None:
        self._clear_auth_error()
        if self.pw_field is None or self.strength_bar is None or self.strength_lbl is None:
            return
        pw = self.pw_field.get()
        info = estimate_password_strength(pw)
        p = self.palette
        color = p[str(info['color_key'])]
        self.strength_bar.set(float(info['progress']))
        self.strength_bar.configure(progress_color=color)
        self.strength_lbl.configure(text=str(info['label']), text_color=color)

        for lbl_widget, (text, passed) in zip(self.strength_checks, info['checks']):  # type: ignore[arg-type]
            lbl_widget.configure(
                text=f'✓ {text}' if passed else f'○ {text}',
                text_color=p['success'] if passed else p['muted'],
            )

        if self.confirm_field is not None:
            cf = self.confirm_field.get()
            if cf and cf != pw:
                self.confirm_field.set_error(True)
            else:
                self.confirm_field.set_error(False)

    def _set_auth_loading(self, loading: bool, message: str = '') -> None:
        self._busy = loading
        if self.pw_field is not None:
            self.pw_field.set_enabled(not loading)
        if self.confirm_field is not None:
            self.confirm_field.set_enabled(not loading)
        if self.auth_submit_btn is not None:
            setup = not self.vault.initialized
            self.auth_submit_btn.configure(
                state='disabled' if loading else 'normal',
                text='Memverifikasi...' if loading else ('Buat Brankas' if setup else 'Buka Brankas'),
            )
        if self.auth_loader is not None and self.auth_status_lbl is not None:
            if loading:
                self.auth_status_lbl.configure(text=message)
                self.auth_status_lbl.pack(anchor='w', pady=(0, 4), before=self.auth_submit_btn)
                self.auth_loader.pack(fill='x', pady=(0, 8), before=self.auth_submit_btn)
                self.auth_loader.start()
            else:
                self.auth_loader.stop()
                self.auth_loader.pack_forget()
                self.auth_status_lbl.pack_forget()

    def _submit_auth(self) -> None:
        if self._busy or self.pw_field is None:
            return
        self._clear_auth_error()
        setup = not self.vault.initialized
        pw = self.pw_field.get()

        if not pw:
            self.audio.play('access_denied')
            self._show_auth_error('Master password wajib diisi.')
            return
        if setup:
            if len(pw) < 12:
                self.audio.play('access_denied')
                self._show_auth_error('Gunakan master password minimal 12 karakter.')
                return
            if self.confirm_field is not None and pw != self.confirm_field.get():
                self.audio.play('access_denied')
                self._show_auth_error('Konfirmasi master password tidak sama.', confirm_only=True)
                return

        self.audio.play('click')
        self._set_auth_loading(
            True,
            'Menyiapkan kunci Argon2id dan brankas...' if setup else 'Memverifikasi master password (Argon2id)...',
        )
        if self.lock_icon is not None:
            self.lock_icon.set_state('verifying')

        gen = self._session_gen

        def _worker() -> None:
            err: Optional[str] = None
            try:
                if setup:
                    self.vault.setup(pw)
                else:
                    self.vault.unlock(pw)
            except (VaultError, OSError) as exc:
                err = str(exc)

            def _finish() -> None:
                if gen != self._session_gen or not self.root.winfo_exists():
                    return
                self._set_auth_loading(False)
                if err is not None:
                    self.audio.play('access_denied')
                    self._show_auth_error(err)
                    if self.pw_field is not None:
                        self._timers.after(25, lambda: self.pw_field.focus_input() if self.pw_field and self.pw_field.winfo_exists() else None)
                    return
                self.activity()
                self.audio.play('unlock_success')
                if self.lock_icon is not None:
                    self.lock_icon.set_state('unlocked', on_complete=self._enter_dashboard_after_auth)
                else:
                    self._enter_dashboard_after_auth()

            self._post_ui(gen, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def _enter_dashboard_after_auth(self) -> None:
        if not self.vault.unlocked or not self.root.winfo_exists():
            return
        self.audio.play('transition')
        self.dashboard(use_cache=False)

    # ------------------------------------------------------------------
    # Dashboard screen
    # ------------------------------------------------------------------
    def dashboard(self, use_cache: bool = False) -> None:
        body = self._build_shell()
        p = self.palette

        container = ctk.CTkFrame(body, fg_color='transparent')
        container.pack(fill='both', expand=True, padx=24, pady=(18, 12))

        # Top workspace header row
        top_row = ctk.CTkFrame(container, fg_color='transparent')
        top_row.pack(fill='x', pady=(0, 14))

        title_col = ctk.CTkFrame(top_row, fg_color='transparent')
        title_col.pack(side='left')
        ctk.CTkLabel(
            title_col,
            text='Dokumen Brankas',
            text_color=p['ink'],
            font=(FONT_UI, 22, 'bold'),
            anchor='w',
        ).pack(anchor='w')
        ctk.CTkLabel(
            title_col,
            text='Nama dan isi berkas tersimpan dalam bentuk terenkripsi (.k5vault) dan diverifikasi ulang.',
            text_color=p['muted'],
            font=(FONT_UI, 11),
            anchor='w',
        ).pack(anchor='w', pady=(2, 0))

        lock_btn = ctk.CTkButton(
            top_row,
            text='⛨  Kunci Brankas',
            height=38,
            width=146,
            corner_radius=9,
            fg_color=p['danger_bg'],
            hover_color=p['danger_border'],
            text_color=p['danger'],
            font=(FONT_UI, 12, 'bold'),
            command=self.lock,
        )
        lock_btn.pack(side='right', anchor='n', pady=4)

        # 4-column responsive metric strip
        stats_row = ctk.CTkFrame(container, fg_color='transparent')
        stats_row.pack(fill='x', pady=(0, 14))
        for col in range(4):
            stats_row.grid_columnconfigure(col, weight=1, uniform='stats')

        self.stat_total = StatCard(
            stats_row, p, 'TOTAL DOKUMEN', '0', 'Berkas .k5vault lokal', 'ink',
            timers=self._timers, reduce_motion=self.reduce_motion,
        )
        self.stat_total.grid(row=0, column=0, sticky='ew', padx=(0, 10))

        self.stat_valid = StatCard(
            stats_row, p, 'DOKUMEN VALID', '0', 'Integritas tag terverifikasi', 'success', '✓',
            timers=self._timers, reduce_motion=self.reduce_motion,
        )
        self.stat_valid.grid(row=0, column=1, sticky='ew', padx=(0, 10))

        self.stat_bad = StatCard(
            stats_row, p, 'GAGAL VERIFIKASI', '0', 'Tidak ada anomali', 'muted', '!',
            timers=self._timers, reduce_motion=self.reduce_motion,
        )
        self.stat_bad.grid(row=0, column=2, sticky='ew', padx=(0, 10))

        state_txt = 'Terbuka' if self.vault.unlocked else 'Terkunci'
        self.stat_state = StatCard(
            stats_row, p, 'STATUS BRANKAS', state_txt,
            'Sesi aktif • Auto-lock 5 mnt' if self.vault.unlocked else 'Terkunci',
            'success' if self.vault.unlocked else 'muted',
            '●',
            timers=self._timers, reduce_motion=self.reduce_motion,
        )
        self.stat_state.grid(row=0, column=3, sticky='ew')

        # Main workspace card (toolbar + search + table)
        workspace = ctk.CTkFrame(
            container,
            fg_color=p['surface'],
            border_color=p['border'],
            border_width=1,
            corner_radius=14,
        )
        workspace.pack(fill='both', expand=True)

        toolbar = ctk.CTkFrame(workspace, fg_color='transparent')
        toolbar.pack(fill='x', padx=16, pady=(14, 10))

        btn_add = ctk.CTkButton(
            toolbar,
            text='+  Tambah Dokumen',
            height=36,
            corner_radius=9,
            fg_color=p['primary'],
            hover_color=p['primary_hover'],
            text_color=p['primary_fg'],
            font=(FONT_UI, 12, 'bold'),
            command=self.add,
        )
        btn_add.pack(side='left', padx=(0, 8))

        btn_export = ctk.CTkButton(
            toolbar,
            text='↗  Buka / Simpan Salinan',
            height=36,
            corner_radius=9,
            fg_color=p['secondary_bg'],
            hover_color=p['secondary_hover'],
            text_color=p['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self.export,
        )
        btn_export.pack(side='left', padx=(0, 8))

        btn_cipher = ctk.CTkButton(
            toolbar,
            text='#  Lihat Ciphertext',
            height=36,
            corner_radius=9,
            fg_color=p['secondary_bg'],
            hover_color=p['secondary_hover'],
            text_color=p['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self.cipher,
        )
        btn_cipher.pack(side='left', padx=(0, 8))

        btn_backup = ctk.CTkButton(
            toolbar,
            text='↓  Cadangkan',
            height=36,
            corner_radius=9,
            fg_color=p['secondary_bg'],
            hover_color=p['secondary_hover'],
            text_color=p['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self.backup,
        )
        btn_backup.pack(side='left', padx=(0, 8))

        btn_refresh = ctk.CTkButton(
            toolbar,
            text='↔  Muat Ulang',
            height=36,
            width=110,
            corner_radius=9,
            fg_color=p['secondary_bg'],
            hover_color=p['secondary_hover'],
            text_color=p['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=lambda: self.refresh(notify=True),
        )
        btn_refresh.pack(side='left')

        self.action_buttons = [btn_add, btn_export, btn_cipher, btn_backup, btn_refresh]
        for btn in (*self.action_buttons, lock_btn):
            btn.bind('<Enter>', lambda _e: self.audio.play('hover'), add='+')

        # Local search box on the right side of toolbar (no textvariable so placeholder renders)
        search_wrap = ctk.CTkFrame(toolbar, fg_color='transparent')
        search_wrap.pack(side='right')

        self.search_entry = ctk.CTkEntry(
            search_wrap,
            placeholder_text='Cari dokumen...',
            placeholder_text_color=p['muted'],
            width=190,
            height=36,
            corner_radius=9,
            fg_color=p['input_bg'],
            border_color=p['input_border'],
            text_color=p['ink'],
            font=(FONT_UI, 11),
        )
        self.search_entry.pack(side='left')
        self.search_entry.bind('<KeyRelease>', lambda _e: self._apply_search())

        # Document table
        self.table = DocumentTable(
            workspace,
            palette=p,
            on_select=lambda item: self.audio.play('click') if item is not None else None,
            on_double_click=lambda _item: self.export(),
            on_add_click=self.add,
            on_clear_search=self._clear_search,
        )
        self.table.pack(fill='both', expand=True, padx=16, pady=(2, 12))

        # Safety note bar inside workspace
        ctk.CTkLabel(
            workspace,
            text='Catatan keamanan: File sumber asli tidak otomatis dihapus. Salinan hasil dekripsi berada di luar perlindungan brankas.',
            text_color=p['muted'],
            font=(FONT_UI, 10),
            anchor='w',
        ).pack(anchor='w', padx=16, pady=(0, 12))

        # Keyboard navigation for table
        self.root.bind('<Up>', lambda _e: self.table.move_selection(-1) if self.table else None)
        self.root.bind('<Down>', lambda _e: self.table.move_selection(1) if self.table else None)

        if use_cache:
            self._apply_records_to_ui(self._records_cache)
        else:
            self.refresh()

    def _set_actions_enabled(self, enabled: bool) -> None:
        state = 'normal' if enabled else 'disabled'
        for btn in self.action_buttons:
            try:
                if btn.winfo_exists():
                    btn.configure(state=state)
            except tk.TclError:
                pass

    def set_search(self, query: str) -> None:
        if hasattr(self, 'search_entry') and self.search_entry is not None and self.search_entry.winfo_exists():
            self.search_entry.delete(0, 'end')
            if query:
                self.search_entry.insert(0, query)
        self._apply_search()

    def _apply_search(self) -> None:
        query = ''
        if hasattr(self, 'search_entry') and self.search_entry is not None and self.search_entry.winfo_exists():
            query = self.search_entry.get()
        if self.table is not None:
            self.table.set_filter(query)

    def _clear_search(self) -> None:
        self.set_search('')

    def _apply_records_to_ui(self, items: List[Dict[str, object]]) -> None:
        self._records_cache = list(items)
        total = len(items)
        good = sum(1 for it in items if it['valid'])
        bad = total - good

        if self.stat_total is not None:
            self.stat_total.animate_count(total, f'{total} berkas .k5vault tersimpan')
        if self.stat_valid is not None:
            self.stat_valid.animate_count(good, 'Integritas AES-GCM terverifikasi', 'success')
        if self.stat_bad is not None:
            self.stat_bad.animate_count(
                bad,
                'Periksa berkas yang dimodifikasi' if bad > 0 else 'Tidak ada berkas rusak',
                'danger' if bad > 0 else 'muted',
            )
        if self.stat_state is not None:
            unlocked = self.vault.unlocked
            self.stat_state.update_metric(
                'Terbuka' if unlocked else 'Terkunci',
                'Sesi aktif • Auto-lock 5 mnt' if unlocked else 'Brankas terkunci',
                'success' if unlocked else 'muted',
            )
        if self.table is not None:
            self.table.set_items(items)
            self._apply_search()

    # ------------------------------------------------------------------
    # Vault operations (async worker + session generation guard)
    # ------------------------------------------------------------------
    def refresh(self, notify: bool = False) -> None:
        if not self.vault.unlocked or self._busy:
            return
        self._busy = True
        self._set_actions_enabled(False)
        if self.table is not None:
            self.table.set_loading(True, 'Memverifikasi integritas dokumen...')
        gen = self._session_gen

        def _worker() -> None:
            items: List[Dict[str, object]] = []
            err: Optional[str] = None
            try:
                for p in self.vault.records():
                    if gen != self._session_gen:
                        return
                    try:
                        name, data = self.vault.read(p)
                        size_str = f'{len(data) / 1024:,.1f} KB'
                        del data
                        items.append({
                            'id': p.name,
                            'path': p,
                            'physical': p.name,
                            'name': name,
                            'size': size_str,
                            'valid': True,
                            'status_label': 'Valid',
                        })
                    except (VaultError, OSError):
                        items.append({
                            'id': p.name,
                            'path': p,
                            'physical': p.name,
                            'name': f'Berkas tidak valid ({p.stem[:8]})',
                            'size': '—',
                            'valid': False,
                            'status_label': 'Gagal Verifikasi',
                        })
            except (VaultError, OSError) as exc:
                err = str(exc)

            def _finish() -> None:
                if gen != self._session_gen or not self.root.winfo_exists():
                    return
                self._busy = False
                self._set_actions_enabled(True)
                if err is not None:
                    self._notify('Gagal Memuat', err, kind='error')
                    return
                self._apply_records_to_ui(items)
                if notify:
                    self._notify('Daftar Diperbarui', f'{len(items)} dokumen selesai diverifikasi.', kind='success', duration_ms=2400)

            self._post_ui(gen, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def _selected_path(self) -> Optional[Path]:
        if self.table is None or self.table.selected_path is None:
            self._notify('Pilih Dokumen', 'Pilih satu dokumen pada daftar terlebih dahulu.', kind='warning')
            return None
        return self.table.selected_path

    def add(self) -> None:
        if not self.vault.unlocked or self._busy:
            return
        self.audio.play('click')
        path = filedialog.askopenfilename(parent=self.root, title='Pilih dokumen untuk dienkripsi')
        if not path or not self.vault.unlocked:
            return

        self.audio.play('encryption_start')
        self._busy = True
        self._set_actions_enabled(False)
        if self.table is not None:
            self.table.set_loading(True, 'Mengenkripsi dokumen dengan AES-256-GCM...')
        gen = self._session_gen

        def _worker() -> None:
            err: Optional[str] = None
            elapsed_ms = 0.0
            try:
                start = time.perf_counter()
                self.vault.add(path)
                elapsed_ms = (time.perf_counter() - start) * 1000.0
            except (VaultError, OSError) as exc:
                err = str(exc)

            def _finish() -> None:
                if gen != self._session_gen or not self.root.winfo_exists():
                    return
                self._busy = False
                self._set_actions_enabled(True)
                if err is not None:
                    if self.table is not None:
                        self.table.set_loading(False)
                    self._notify('Gagal Menyimpan', err, kind='warning', duration_ms=4800)
                    return
                self._notify(
                    'Enkripsi Berhasil',
                    f'Dokumen tersimpan terenkripsi ({elapsed_ms:.0f} ms). File asli tetap ada di lokasi semula.',
                    kind='success',
                    duration_ms=4200,
                    sound_cue='encryption_success',
                )
                self.refresh()

            self._post_ui(gen, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def _confirm_export(self, doc_name: str) -> bool:
        self.audio.play('notification_warning')
        dlg = ConfirmExportDialog(self.root, self.palette, doc_name)
        self.root.wait_window(dlg)
        return dlg.result

    def export(self) -> None:
        if not self.vault.unlocked or self._busy:
            return
        p = self._selected_path()
        if not p:
            return

        self._busy = True
        self._set_actions_enabled(False)
        gen = self._session_gen

        def _worker() -> None:
            err: Optional[str] = None
            result = None
            try:
                result = self.vault.read(p)
            except (VaultError, OSError) as exc:
                err = str(exc)

            def _finish() -> None:
                if gen != self._session_gen or not self.root.winfo_exists():
                    return
                self._busy = False
                self._set_actions_enabled(True)
                if err is not None or result is None:
                    self._notify(
                        'Dokumen Gagal Diverifikasi',
                        err or 'Dokumen gagal dibuka. Kemungkinan berkas rusak atau telah dimodifikasi.',
                        kind='error',
                        duration_ms=5200,
                        sound_cue='access_denied',
                    )
                    return

                name, data = result
                try:
                    if not self._confirm_export(name):
                        return
                    target = filedialog.asksaveasfilename(
                        parent=self.root,
                        initialfile=name,
                        title='Simpan salinan dokumen',
                    )
                    if not target or not self.vault.unlocked:
                        return
                    target_path = Path(target)
                    if self.vault.folder.resolve() in (target_path.resolve(), *target_path.resolve().parents):
                        raise VaultError('Simpan salinan di luar folder brankas.')
                    atomic_write(target_path, data)
                    self._notify(
                        'Dekripsi Berhasil',
                        f'Salinan "{target_path.name}" berhasil disimpan di luar brankas.',
                        kind='success',
                        duration_ms=4200,
                        sound_cue='decryption_success',
                    )
                except (VaultError, OSError) as exc:
                    self._notify('Gagal Menyimpan Salinan', str(exc), kind='error', duration_ms=4800)
                finally:
                    del data

            self._post_ui(gen, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def cipher(self) -> None:
        if not self.vault.unlocked or self._busy:
            return
        p = self._selected_path()
        if not p:
            return
        try:
            blob = read_bounded(p, MAX_BLOB)
            sample = blob[HEADER.size:HEADER.size + 128]
            hex_lines = [
                'OFFSET  |  00 01 02 03 04 05 06 07   08 09 0A 0B 0C 0D 0E 0F  |  ASCII',
                '--------+-----------------------------------------------------+------------------',
            ]
            for i in range(0, len(sample), 16):
                chunk = sample[i:i + 16]
                left_hex = ' '.join(f'{b:02x}' for b in chunk[:8]).ljust(23)
                right_hex = ' '.join(f'{b:02x}' for b in chunk[8:]).ljust(23)
                ascii_col = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in chunk)
                hex_lines.append(f'0x{i:04x}  |  {left_hex}   {right_hex}  |  {ascii_col}')
            self.audio.play('ciphertext_open')
            CiphertextModal(
                self.root,
                palette=self.palette,
                timers=self._timers,
                physical_name=p.name,
                hex_lines=hex_lines,
                total_bytes=len(blob),
                reduce_motion=self.reduce_motion,
                on_close=lambda: self.audio.play('focus'),
            )
        except (VaultError, OSError) as exc:
            self._notify('Gagal Membaca Berkas', str(exc), kind='error')

    def backup(self) -> None:
        if not self.vault.unlocked or self._busy:
            return
        target = filedialog.asksaveasfilename(
            parent=self.root,
            defaultextension='.zip',
            initialfile=time.strftime('Cadangan_Brankas_%Y%m%d_%H%M%S.zip'),
            filetypes=[('Arsip ZIP', '*.zip')],
            title='Simpan cadangan brankas terenkripsi',
        )
        if not target or not self.vault.unlocked:
            return

        path = Path(target)
        try:
            if self.vault.folder.resolve() in (path.resolve(), *path.resolve().parents):
                raise VaultError('Pilih lokasi cadangan di luar folder brankas.')
        except (VaultError, OSError) as exc:
            self._notify('Lokasi Cadangan Tidak Valid', str(exc), kind='error')
            return

        self._busy = True
        self._set_actions_enabled(False)
        gen = self._session_gen

        def _worker() -> None:
            err: Optional[str] = None
            count = 0
            try:
                files = [self.vault.marker, *self.vault.records()]
                count = len(files)
                fd, temp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
                os.close(fd)
                try:
                    with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_STORED) as z:
                        for item in files:
                            z.write(item, item.name)
                    os.replace(temp, path)
                finally:
                    Path(temp).unlink(missing_ok=True)
            except (VaultError, OSError) as exc:
                err = str(exc)

            def _finish() -> None:
                if gen != self._session_gen or not self.root.winfo_exists():
                    return
                self._busy = False
                self._set_actions_enabled(True)
                if err is not None:
                    self._notify('Gagal Mencadangkan', err, kind='error', duration_ms=4800)
                    return
                self._notify(
                    'Cadangan Berhasil',
                    f'{count} berkas terenkripsi disimpan ke {path.name}. Simpan di media terpisah.',
                    kind='success',
                    duration_ms=4600,
                    sound_cue='backup_success',
                )

            self._post_ui(gen, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def lock(self, reason: Optional[str] = None, auto: bool = False) -> None:
        self._session_gen += 1
        self._busy = False
        self.audio.stop_all()
        self.vault.lock()
        self.screen_lock()
        self.audio.play('auto_lock' if auto else 'vault_lock')
        if reason:
            self._notify('Brankas Terkunci', reason, kind='info', duration_ms=4200, silent=True)


def main() -> None:
    root = ctk.CTk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
