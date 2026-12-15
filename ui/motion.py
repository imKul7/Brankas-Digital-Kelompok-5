"""Motion engine, timer lifecycle registry, animated padlock icon, and toast notifications."""
from __future__ import annotations

import math
import time
import tkinter as tk
from typing import Callable, Dict, Optional, Set

import customtkinter as ctk

from ui.theme import FONT_UI, lerp_hex


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


class TimerRegistry:
    """Tracks Tk after() timers so page transitions and shutdown never leak callbacks."""

    def __init__(self, root: tk.Misc) -> None:
        self._root = root
        self._ids: Set[str] = set()

    def after(self, delay_ms: int, fn: Callable[[], None]) -> str:
        holder: list[str] = []

        def _wrapped() -> None:
            if holder:
                self._ids.discard(holder[0])
            try:
                if self._root.winfo_exists():
                    fn()
            except tk.TclError:
                pass

        tid = self._root.after(max(1, int(delay_ms)), _wrapped)
        holder.append(tid)
        self._ids.add(tid)
        return tid

    def cancel(self, tid: Optional[str]) -> None:
        if not tid:
            return
        self._ids.discard(tid)
        try:
            self._root.after_cancel(tid)
        except tk.TclError:
            pass

    def cancel_all(self) -> None:
        for tid in list(self._ids):
            try:
                self._root.after_cancel(tid)
            except tk.TclError:
                pass
        self._ids.clear()

    @property
    def active_count(self) -> int:
        return len(self._ids)


def animate_value(
    timers: TimerRegistry,
    duration_ms: int,
    on_frame: Callable[[float], None],
    on_done: Optional[Callable[[], None]] = None,
    reduce_motion: bool = False,
    frame_ms: int = 16,
) -> Optional[str]:
    """Run an ease-out animation from 0.0 to 1.0 using Tk after()."""
    if reduce_motion or duration_ms <= 0:
        on_frame(1.0)
        if on_done:
            on_done()
        return None

    start = time.perf_counter()
    duration_s = duration_ms / 1000.0
    state = {'tid': None}

    def _step() -> None:
        elapsed = time.perf_counter() - start
        t = min(1.0, elapsed / duration_s)
        on_frame(ease_out_cubic(t))
        if t < 1.0:
            state['tid'] = timers.after(frame_ms, _step)
        elif on_done:
            on_done()

    state['tid'] = timers.after(1, _step)
    return state['tid']


def animate_border(
    timers: TimerRegistry,
    widget: ctk.CTkBaseClass,
    start_hex: str,
    end_hex: str,
    duration_ms: int = 160,
    reduce_motion: bool = False,
) -> None:
    """Smoothly transition a CTk widget's border_color."""
    def _apply(p: float) -> None:
        try:
            if widget.winfo_exists():
                widget.configure(border_color=lerp_hex(start_hex, end_hex, p))
        except tk.TclError:
            pass

    animate_value(timers, duration_ms, _apply, reduce_motion=reduce_motion)


class AnimatedLockIcon(tk.Canvas):
    """Vector padlock icon with smooth unlock, verifying pulse, and error shake."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        timers: TimerRegistry,
        size: int = 64,
        reduce_motion: bool = False,
    ) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=palette['surface'],
            highlightthickness=0,
            bd=0,
        )
        self._palette = palette
        self._timers = timers
        self._size = size
        self._reduce_motion = reduce_motion
        self._state = 'locked'
        self._unlock_progress = 0.0
        self._shake_offset = 0.0
        self._pulse_angle = 0
        self._pulse_tid: Optional[str] = None
        self._draw()

    def set_reduce_motion(self, reduce_motion: bool) -> None:
        self._reduce_motion = reduce_motion

    def apply_palette(self, palette: Dict[str, str]) -> None:
        self._palette = palette
        self.configure(bg=palette['surface'])
        self._draw()

    def set_state(self, state: str, on_complete: Optional[Callable[[], None]] = None) -> None:
        self._timers.cancel(self._pulse_tid)
        self._pulse_tid = None
        self._state = state
        self._shake_offset = 0.0

        if state == 'locked':
            self._unlock_progress = 0.0
            self._draw()
            if on_complete:
                on_complete()
        elif state == 'verifying':
            self._unlock_progress = 0.0
            self._pulse_angle = 0
            self._draw()
            if not self._reduce_motion:
                self._tick_pulse()
        elif state == 'unlocked':
            def _frame(p: float) -> None:
                self._unlock_progress = p
                self._draw()
            animate_value(
                self._timers,
                220,
                _frame,
                on_done=on_complete,
                reduce_motion=self._reduce_motion,
            )
        elif state == 'error':
            self._unlock_progress = 0.0
            def _shake(p: float) -> None:
                self._shake_offset = math.sin(p * math.pi * 4.0) * 4.0 * (1.0 - p)
                self._draw()
            animate_value(
                self._timers,
                200,
                _shake,
                on_done=on_complete,
                reduce_motion=self._reduce_motion,
            )

    def _tick_pulse(self) -> None:
        if self._state != 'verifying' or not self.winfo_exists():
            return
        self._pulse_angle = (self._pulse_angle + 18) % 360
        self._draw()
        self._pulse_tid = self._timers.after(36, self._tick_pulse)

    def _draw(self) -> None:
        if not self.winfo_exists():
            return
        self.delete('all')
        s = self._size
        p = self._palette
        dx = self._shake_offset

        if self._state == 'unlocked':
            bg_circle = p['success_bg']
            accent = p['success']
            ring = p['success_border']
        elif self._state == 'error':
            bg_circle = p['danger_bg']
            accent = p['danger']
            ring = p['danger_border']
        else:
            bg_circle = p['primary_soft']
            accent = p['primary']
            ring = p['border']

        pad = 3
        self.create_oval(pad, pad, s - pad, s - pad, fill=bg_circle, outline=ring, width=1.5)

        if self._state == 'verifying':
            self.create_arc(
                pad, pad, s - pad, s - pad,
                start=self._pulse_angle,
                extent=100,
                style='arc',
                outline=p['primary'],
                width=2.5,
            )

        cx = s / 2.0 + dx
        cy = s / 2.0 + 3.0

        # Shackle (lifts up and shifts slightly right on unlock)
        lift = self._unlock_progress * 6.5
        shift = self._unlock_progress * 3.5
        sh_w = s * 0.24
        sh_h = s * 0.22
        x0 = cx - sh_w / 2.0 + shift
        x1 = cx + sh_w / 2.0 + shift
        y_top = cy - s * 0.26 - lift
        y_mid = cy - s * 0.04 - lift

        # Shackle arc
        self.create_arc(
            x0, y_top, x1, y_top + sh_h,
            start=0, extent=180, style='arc', outline=accent, width=3.0,
        )
        # Left leg (stays anchored slightly lower)
        self.create_line(x0, y_top + sh_h / 2.0, x0, y_mid + 3.0, fill=accent, width=3.0, capstyle='round')
        # Right leg (lifts clear when unlocked)
        right_end = y_mid + 3.0 - self._unlock_progress * 5.0
        self.create_line(x1, y_top + sh_h / 2.0, x1, right_end, fill=accent, width=3.0, capstyle='round')

        # Padlock body (rounded feel via layered rects/ovals)
        bw = s * 0.42
        bh = s * 0.30
        bx0, by0 = cx - bw / 2.0, cy - 3.0
        bx1, by1 = cx + bw / 2.0, cy - 3.0 + bh
        r = 4.0
        self._rounded_rect(bx0, by0, bx1, by1, r, fill=accent, outline=accent)

        # Keyhole
        ky = (by0 + by1) / 2.0 - 1.5
        self.create_oval(cx - 2.6, ky - 2.6, cx + 2.6, ky + 2.6, fill=bg_circle, outline='')
        self.create_line(cx, ky + 1.5, cx, ky + 6.0, fill=bg_circle, width=2.2, capstyle='round')

    def _rounded_rect(self, x0: float, y0: float, x1: float, y1: float, r: float, **kw) -> None:
        pts = [
            x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
            x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
            x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
        ]
        self.create_polygon(pts, smooth=True, **kw)


class VaultBrandLogo(tk.Canvas):
    """Original Brankas Digital shield + padlock + K5 vector emblem."""

    def __init__(self, parent: tk.Misc, palette: Dict[str, str], size: int = 42) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=palette['header_bg'],
            highlightthickness=0,
            bd=0,
        )
        self._size = size
        self._draw(palette)

    def _draw(self, p: Dict[str, str]) -> None:
        self.delete('all')
        s = self._size
        # Shield polygon
        shield = [
            s * 0.50, s * 0.06,
            s * 0.88, s * 0.20,
            s * 0.86, s * 0.56,
            s * 0.72, s * 0.80,
            s * 0.50, s * 0.94,
            s * 0.28, s * 0.80,
            s * 0.14, s * 0.56,
            s * 0.12, s * 0.20,
        ]
        self.create_polygon(
            shield,
            fill=p['primary'],
            outline=lerp_hex(p['primary'], '#FFFFFF', 0.35),
            width=1.5,
            smooth=False,
        )
        # Subtle inner shield highlight
        inner = [
            s * 0.50, s * 0.13,
            s * 0.80, s * 0.24,
            s * 0.78, s * 0.54,
            s * 0.67, s * 0.74,
            s * 0.50, s * 0.86,
            s * 0.33, s * 0.74,
            s * 0.22, s * 0.54,
            s * 0.20, s * 0.24,
        ]
        self.create_polygon(
            inner,
            fill=lerp_hex(p['primary'], '#0F172A', 0.18),
            outline='',
        )
        # Padlock shackle inside shield
        cx, cy = s * 0.50, s * 0.52
        self.create_arc(
            cx - s * 0.12, cy - s * 0.24, cx + s * 0.12, cy - s * 0.02,
            start=0, extent=180, style='arc', outline='#FFFFFF', width=2.2,
        )
        self.create_line(cx - s * 0.12, cy - s * 0.13, cx - s * 0.12, cy - s * 0.04, fill='#FFFFFF', width=2.2)
        self.create_line(cx + s * 0.12, cy - s * 0.13, cx + s * 0.12, cy - s * 0.04, fill='#FFFFFF', width=2.2)
        # Padlock body
        self.create_rectangle(
            cx - s * 0.17, cy - s * 0.05, cx + s * 0.17, cy + s * 0.18,
            fill='#FFFFFF', outline='',
        )
        # Micro K5 mark inside padlock body
        self.create_text(
            cx, cy + s * 0.065,
            text='5',
            fill=p['primary'],
            font=(FONT_UI, max(8, int(s * 0.20)), 'bold'),
        )


class AmbientBackdrop(tk.Canvas):
    """Ultra-subtle static ambient lighting canvas for auth screen (zero CPU loop)."""

    def __init__(self, parent: tk.Misc, palette: Dict[str, str], reduce_motion: bool = False) -> None:
        super().__init__(parent, bg=palette['bg'], highlightthickness=0, bd=0)
        self._palette = palette
        self._reduce_motion = reduce_motion
        self._last_size = (0, 0)
        self.bind('<Configure>', self._on_resize)

    def _on_resize(self, event) -> None:
        w, h = event.width, event.height
        if w < 10 or h < 10 or (w, h) == self._last_size:
            return
        self._last_size = (w, h)
        self._draw(w, h)

    def _draw(self, w: int, h: int) -> None:
        self.delete('all')
        p = self._palette
        bg = p['bg']
        is_dark = p['mode'] == 'dark'
        # Soft radial-like layered halos (very restrained alpha, zero neon)
        primary_tint = '#3B82F6' if is_dark else '#2563EB'
        secondary_tint = '#0EA5E9' if is_dark else '#1D4ED8'

        # Top-left soft halo behind card
        cx1, cy1 = w * 0.34, h * 0.36
        steps = 4 if self._reduce_motion else 6
        max_r1 = min(w, h) * 0.56
        peak1 = 0.095 if is_dark else 0.055
        for i in range(steps, 0, -1):
            frac = i / steps
            r = max_r1 * frac
            alpha = peak1 * (1.0 - frac * 0.72)
            col = lerp_hex(bg, primary_tint, alpha)
            self.create_oval(cx1 - r, cy1 - r * 0.78, cx1 + r, cy1 + r * 0.78, fill=col, outline='')

        # Bottom-right subtle counterbalance halo
        cx2, cy2 = w * 0.68, h * 0.68
        max_r2 = min(w, h) * 0.44
        peak2 = 0.065 if is_dark else 0.038
        for i in range(steps, 0, -1):
            frac = i / steps
            r = max_r2 * frac
            alpha = peak2 * (1.0 - frac * 0.75)
            col = lerp_hex(bg, secondary_tint, alpha)
            self.create_oval(cx2 - r, cy2 - r * 0.72, cx2 + r, cy2 + r * 0.72, fill=col, outline='')


class ToastManager:
    """Non-blocking floating toast notifications with top-right anchor and duration bar."""

    def __init__(self, root: tk.Misc, timers: TimerRegistry) -> None:
        self._root = root
        self._timers = timers
        self._frame: Optional[ctk.CTkFrame] = None
        self._dismiss_tid: Optional[str] = None
        self._progress_tid: Optional[str] = None
        self._palette: Dict[str, str] = {}
        self._reduce_motion = False

    def configure(self, palette: Dict[str, str], reduce_motion: bool) -> None:
        self._palette = palette
        self._reduce_motion = reduce_motion

    def clear(self) -> None:
        self._timers.cancel(self._dismiss_tid)
        self._timers.cancel(self._progress_tid)
        self._dismiss_tid = None
        self._progress_tid = None
        if self._frame is not None:
            try:
                if self._frame.winfo_exists():
                    self._frame.destroy()
            except tk.TclError:
                pass
            self._frame = None

    def show(
        self,
        title: str,
        message: str = '',
        kind: str = 'info',
        duration_ms: int = 3800,
    ) -> None:
        self.clear()
        if not self._palette or not self._root.winfo_exists():
            return
        p = self._palette

        if kind == 'success':
            accent, badge_bg, icon = p['success'], p['success_bg'], '✓'
        elif kind == 'error':
            accent, badge_bg, icon = p['danger'], p['danger_bg'], '✕'
        elif kind == 'warning':
            accent, badge_bg, icon = p['warning'], p['warning_bg'], '!'
        else:
            accent, badge_bg, icon = p['primary'], p['primary_soft'], 'i'

        frame = ctk.CTkFrame(
            self._root,
            fg_color=p['surface'],
            border_color=accent,
            border_width=1,
            corner_radius=12,
        )
        self._frame = frame

        inner = ctk.CTkFrame(frame, fg_color='transparent')
        inner.pack(fill='both', expand=True, padx=14, pady=(10, 8))

        badge = ctk.CTkLabel(
            inner,
            text=icon,
            width=26,
            height=26,
            corner_radius=13,
            fg_color=badge_bg,
            text_color=accent,
            font=(FONT_UI, 12, 'bold'),
        )
        badge.pack(side='left', anchor='n', padx=(0, 10), pady=1)

        text_box = ctk.CTkFrame(inner, fg_color='transparent')
        text_box.pack(side='left', fill='both', expand=True)

        ctk.CTkLabel(
            text_box,
            text=title,
            text_color=p['ink'],
            font=(FONT_UI, 12, 'bold'),
            anchor='w',
            justify='left',
        ).pack(anchor='w')

        if message:
            ctk.CTkLabel(
                text_box,
                text=message,
                text_color=p['muted'],
                font=(FONT_UI, 11),
                anchor='w',
                justify='left',
                wraplength=300,
            ).pack(anchor='w', pady=(2, 0))

        close_btn = ctk.CTkButton(
            inner,
            text='×',
            width=24,
            height=24,
            corner_radius=6,
            fg_color='transparent',
            hover_color=p['secondary_hover'],
            text_color=p['muted'],
            font=(FONT_UI, 14, 'bold'),
            command=self.clear,
        )
        close_btn.pack(side='right', anchor='n', padx=(8, 0))

        # Duration indicator bar at bottom of toast
        bar = ctk.CTkProgressBar(
            frame,
            height=3,
            corner_radius=2,
            fg_color=p['border'],
            progress_color=accent,
        )
        bar.set(1.0)
        bar.pack(fill='x', padx=10, pady=(0, 6))

        # Anchor top-right below header (y=74) so bottom footer/notes are never covered
        def _slide(progress: float) -> None:
            if not frame.winfo_exists():
                return
            y_pos = 58 + int(round(16 * progress))
            frame.place(relx=1.0, rely=0.0, anchor='ne', x=-20, y=y_pos)
            frame.lift()

        animate_value(self._timers, 180, _slide, reduce_motion=self._reduce_motion)

        if duration_ms > 0:
            if not self._reduce_motion:
                start_t = time.perf_counter()
                dur_s = duration_ms / 1000.0

                def _tick_bar() -> None:
                    if self._frame is not frame or not frame.winfo_exists():
                        return
                    rem = max(0.0, 1.0 - (time.perf_counter() - start_t) / dur_s)
                    try:
                        bar.set(rem)
                    except tk.TclError:
                        return
                    if rem > 0.0:
                        self._progress_tid = self._timers.after(45, _tick_bar)

                self._progress_tid = self._timers.after(45, _tick_bar)

            self._dismiss_tid = self._timers.after(duration_ms, self.clear)
