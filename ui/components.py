"""Reusable UI components for Brankas Dokumen Digital v2.0."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from typing import Callable, Dict, List, Optional

import customtkinter as ctk

from ui.motion import TimerRegistry, animate_border, animate_value
from ui.theme import FONT_MONO, FONT_UI


class ThemeToggleButton(ctk.CTkFrame):
    """Header theme toggle with crisp vector sun/moon icon and hover feedback."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        mode: str,
        command: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            fg_color=palette['header_btn_bg'],
            border_color=palette['header_btn_hover'],
            border_width=1,
            corner_radius=9,
            height=32,
            cursor='hand2',
        )
        self._palette = palette
        self._mode = mode
        self._command = command

        self._canvas = tk.Canvas(
            self,
            width=18,
            height=18,
            bg=palette['header_btn_bg'],
            highlightthickness=0,
            bd=0,
            cursor='hand2',
        )
        self._canvas.pack(side='left', padx=(10, 5), pady=6)

        self._label = ctk.CTkLabel(
            self,
            text='Terang' if mode == 'dark' else 'Gelap',
            text_color=palette['header_fg'],
            font=(FONT_UI, 11, 'bold'),
            cursor='hand2',
        )
        self._label.pack(side='left', padx=(0, 10), pady=4)

        self._draw_icon(palette['header_btn_bg'])

        for w in (self, self._canvas, self._label):
            w.bind('<Button-1>', lambda _e: self._command())
            w.bind('<Enter>', self._on_enter)
            w.bind('<Leave>', self._on_leave)

    def _draw_icon(self, bg_hex: str) -> None:
        c = self._canvas
        c.configure(bg=bg_hex)
        c.delete('all')
        if self._mode == 'dark':
            # Sun icon (switch to Light mode)
            sun = '#FBBF24'
            c.create_oval(5, 5, 13, 13, fill=sun, outline='')
            for x0, y0, x1, y1 in (
                (9, 1, 9, 3), (9, 15, 9, 17), (1, 9, 3, 9), (15, 9, 17, 9),
                (3, 3, 4.5, 4.5), (13.5, 13.5, 15, 15), (13.5, 4.5, 15, 3), (3, 15, 4.5, 13.5),
            ):
                c.create_line(x0, y0, x1, y1, fill=sun, width=1.6, capstyle='round')
        else:
            # Crescent moon icon (switch to Dark mode)
            moon = '#E2E8F0'
            c.create_oval(3, 3, 15, 15, fill=moon, outline='')
            c.create_oval(7, 2, 16, 11, fill=bg_hex, outline='')

    def _on_enter(self, _e=None) -> None:
        hov = self._palette['header_btn_hover']
        self.configure(fg_color=hov)
        self._draw_icon(hov)

    def _on_leave(self, _e=None) -> None:
        base = self._palette['header_btn_bg']
        self.configure(fg_color=base)
        self._draw_icon(base)


class AudioControlPill(ctk.CTkFrame):
    """Compact header audio toggle (vector speaker icon) + volume slider (0-100%)."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        enabled: bool,
        volume: float,
        on_toggle: Callable[[], None],
        on_volume: Callable[[float], None],
    ) -> None:
        super().__init__(
            parent,
            fg_color=palette['header_btn_bg'],
            border_color=palette['header_btn_hover'],
            border_width=1,
            corner_radius=9,
            height=32,
        )
        self._palette = palette
        self._enabled = bool(enabled)
        self._volume = max(0.0, min(1.0, float(volume)))
        self._on_toggle = on_toggle
        self._on_volume = on_volume

        self._canvas = tk.Canvas(
            self,
            width=18,
            height=18,
            bg=palette['header_btn_bg'],
            highlightthickness=0,
            bd=0,
            cursor='hand2',
        )
        self._canvas.pack(side='left', padx=(8, 4), pady=6)
        self._canvas.bind('<Button-1>', lambda _e: self._on_toggle())

        self._slider = ctk.CTkSlider(
            self,
            from_=0.0,
            to=1.0,
            width=58,
            height=14,
            bg_color=palette['header_btn_bg'],
            button_length=8,
            button_corner_radius=4,
            fg_color=palette['border'],
            progress_color=palette['primary'],
            button_color='#E2E8F0',
            button_hover_color='#FFFFFF',
            command=self._handle_slide,
        )
        self._slider.set(self._volume if self._enabled else 0.0)
        self._slider.pack(side='left', padx=(2, 4))

        self._pct = ctk.CTkLabel(
            self,
            text=self._pct_text(),
            text_color=palette['header_muted'] if not self._enabled or self._volume <= 0.0 else palette['header_fg'],
            font=(FONT_UI, 10, 'bold'),
            width=30,
            anchor='e',
            cursor='hand2',
        )
        self._pct.pack(side='left', padx=(0, 8))
        self._pct.bind('<Button-1>', lambda _e: self._on_toggle())

        self._draw_speaker()

    def _pct_text(self) -> str:
        if not self._enabled or self._volume <= 0.0:
            return 'OFF'
        return f'{int(round(self._volume * 100))}%'

    def _handle_slide(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, float(value)))
        self._enabled = self._volume > 0.0
        self._pct.configure(
            text=self._pct_text(),
            text_color=self._palette['header_muted'] if not self._enabled else self._palette['header_fg'],
        )
        self._draw_speaker()
        self._on_volume(self._volume)

    def _draw_speaker(self) -> None:
        c = self._canvas
        c.delete('all')
        muted = (not self._enabled) or self._volume <= 0.0
        col = self._palette['header_muted'] if muted else '#60A5FA'
        # Speaker cone
        c.create_polygon(2, 6.5, 6, 6.5, 10, 3, 10, 15, 6, 11.5, 2, 11.5, fill=col, outline='')
        if muted:
            c.create_line(12.5, 6, 16.5, 12, fill='#F87171', width=1.6, capstyle='round')
            c.create_line(16.5, 6, 12.5, 12, fill='#F87171', width=1.6, capstyle='round')
        else:
            c.create_arc(9, 5.5, 14, 12.5, start=-45, extent=90, style='arc', outline=col, width=1.5)
            if self._volume >= 0.45:
                c.create_arc(10, 3.5, 17, 14.5, start=-45, extent=90, style='arc', outline=col, width=1.4)


class PasswordField(ctk.CTkFrame):
    """Modern password input with smooth focus border animation and show/hide toggle."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        timers: TimerRegistry,
        placeholder: str = 'Masukkan master password',
        reduce_motion: bool = False,
        on_change: Optional[Callable[[str], None]] = None,
        on_submit: Optional[Callable[[], None]] = None,
        on_focus: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(
            parent,
            fg_color=palette['input_bg'],
            border_color=palette['input_border'],
            border_width=1.5,
            corner_radius=10,
            height=44,
        )
        self.pack_propagate(False)
        self._palette = palette
        self._timers = timers
        self._reduce_motion = reduce_motion
        self._visible = False
        self._focused = False
        self._has_error = False
        self._on_change = on_change
        self._on_focus = on_focus

        self._var = tk.StringVar()
        if on_change:
            self._var.trace_add('write', lambda *_: on_change(self._var.get()))

        self.entry = ctk.CTkEntry(
            self,
            textvariable=self._var,
            placeholder_text=placeholder,
            placeholder_text_color=palette['muted'],
            show='•',
            fg_color='transparent',
            border_width=0,
            text_color=palette['ink'],
            font=(FONT_UI, 13),
            height=38,
        )
        self.entry.pack(side='left', fill='both', expand=True, padx=(10, 4), pady=2)

        self.toggle_btn = ctk.CTkButton(
            self,
            text='◉ Lihat',
            width=84,
            height=30,
            corner_radius=7,
            fg_color=palette['secondary_bg'],
            hover_color=palette['secondary_hover'],
            text_color=palette['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self.toggle_visibility,
        )
        self.toggle_btn.pack(side='right', padx=(0, 6), pady=6)

        self.entry.bind('<FocusIn>', self._on_focus_in, add='+')
        self.entry.bind('<FocusOut>', self._on_focus_out, add='+')
        self.bind('<Enter>', self._on_hover_in, add='+')
        self.bind('<Leave>', self._on_hover_out, add='+')
        if on_submit:
            self.entry.bind('<Return>', lambda _e: on_submit(), add='+')

    def get(self) -> str:
        return self._var.get()

    def set(self, value: str) -> None:
        self._var.set(value)

    def clear(self) -> None:
        self._var.set('')

    def focus_input(self) -> None:
        try:
            if self.winfo_exists() and self.entry.winfo_exists():
                self.entry._entry.focus_set()
        except tk.TclError:
            pass

    def set_enabled(self, enabled: bool) -> None:
        state = 'normal' if enabled else 'disabled'
        self.entry.configure(state=state)
        self.toggle_btn.configure(state=state)

    def toggle_visibility(self) -> None:
        self._visible = not self._visible
        self.entry.configure(show='' if self._visible else '•')
        self.toggle_btn.configure(text='⊘ Sembunyi' if self._visible else '◉ Lihat')

    def set_error(self, has_error: bool) -> None:
        self._has_error = has_error
        target = self._palette['danger'] if has_error else (
            self._palette['input_focus'] if self._focused else self._palette['input_border']
        )
        self.configure(border_color=target)

    def _on_hover_in(self, _event=None) -> None:
        if not self._focused and not self._has_error:
            self.configure(border_color=self._palette['border_strong'])

    def _on_hover_out(self, _event=None) -> None:
        if not self._focused and not self._has_error:
            self.configure(border_color=self._palette['input_border'])

    def _on_focus_in(self, _event=None) -> None:
        self._focused = True
        if self._on_focus:
            self._on_focus()
        start = self._palette['danger'] if self._has_error else self._palette['input_border']
        end = self._palette['danger'] if self._has_error else self._palette['input_focus']
        animate_border(self._timers, self, start, end, 150, self._reduce_motion)

    def _on_focus_out(self, _event=None) -> None:
        self._focused = False
        start = self._palette['danger'] if self._has_error else self._palette['input_focus']
        end = self._palette['danger'] if self._has_error else self._palette['input_border']
        animate_border(self._timers, self, start, end, 150, self._reduce_motion)


class StatCard(ctk.CTkFrame):
    """Minimalist security metric summary card with subtle hover & animated counter."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        label: str,
        value: str = '0',
        subtitle: str = '',
        accent_key: str = 'ink',
        badge_text: str = '',
        timers: Optional[TimerRegistry] = None,
        reduce_motion: bool = False,
    ) -> None:
        super().__init__(
            parent,
            fg_color=palette['surface'],
            border_color=palette['border'],
            border_width=1,
            corner_radius=12,
        )
        self._palette = palette
        self._accent_key = accent_key
        self._timers = timers
        self._reduce_motion = reduce_motion
        self._current_int: int = int(value) if value.isdigit() else 0

        inner = ctk.CTkFrame(self, fg_color='transparent')
        inner.pack(fill='both', expand=True, padx=16, pady=13)

        top = ctk.CTkFrame(inner, fg_color='transparent')
        top.pack(fill='x')

        self.label_lbl = ctk.CTkLabel(
            top,
            text=label,
            text_color=palette['muted'],
            font=(FONT_UI, 11, 'bold'),
            anchor='w',
        )
        self.label_lbl.pack(side='left')

        self.badge_lbl = ctk.CTkLabel(
            top,
            text=badge_text,
            text_color=palette[accent_key],
            font=(FONT_UI, 10, 'bold'),
            anchor='e',
        )
        if badge_text:
            self.badge_lbl.pack(side='right')

        self.value_lbl = ctk.CTkLabel(
            inner,
            text=value,
            text_color=palette[accent_key],
            font=(FONT_UI, 24, 'bold'),
            anchor='w',
        )
        self.value_lbl.pack(anchor='w', pady=(4, 0))

        self.sub_lbl = ctk.CTkLabel(
            inner,
            text=subtitle,
            text_color=palette['muted'],
            font=(FONT_UI, 10),
            anchor='w',
        )
        self.sub_lbl.pack(anchor='w', pady=(2, 0))

        for w in (self, inner, top, self.label_lbl, self.badge_lbl, self.value_lbl, self.sub_lbl):
            w.bind('<Enter>', self._on_enter, add='+')
            w.bind('<Leave>', self._on_leave, add='+')

    def _on_enter(self, _e=None) -> None:
        if self._timers and not self._reduce_motion:
            animate_border(self._timers, self, self._palette['border'], self._palette['border_strong'], 130, False)
        else:
            self.configure(border_color=self._palette['border_strong'])

    def _on_leave(self, _e=None) -> None:
        if self._timers and not self._reduce_motion:
            animate_border(self._timers, self, self._palette['border_strong'], self._palette['border'], 130, False)
        else:
            self.configure(border_color=self._palette['border'])

    def update_metric(self, value: str, subtitle: str = '', accent_key: Optional[str] = None, badge_text: Optional[str] = None) -> None:
        if accent_key:
            self._accent_key = accent_key
        color = self._palette[self._accent_key]
        self.value_lbl.configure(text=value, text_color=color)
        self.sub_lbl.configure(text=subtitle)
        if badge_text is not None:
            self.badge_lbl.configure(text=badge_text, text_color=color)

    def animate_count(
        self,
        target: int,
        subtitle: str = '',
        accent_key: Optional[str] = None,
    ) -> None:
        """Animate integer metric strictly from previous actual value to new actual value."""
        if accent_key:
            self._accent_key = accent_key
        color = self._palette[self._accent_key]
        self.sub_lbl.configure(text=subtitle)
        start_val = self._current_int
        self._current_int = target

        if self._reduce_motion or self._timers is None or start_val == target:
            self.value_lbl.configure(text=str(target), text_color=color)
            return

        def _frame(p: float) -> None:
            if not self.winfo_exists():
                return
            val = int(round(start_val + (target - start_val) * p))
            self.value_lbl.configure(text=str(val), text_color=color)

        animate_value(self._timers, 220, _frame, reduce_motion=self._reduce_motion)


class DocumentTable(ctk.CTkFrame):
    """Custom styled scrollable document table with badges, hover/selection, search, and states."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        on_select: Optional[Callable[[Optional[Dict[str, object]]], None]] = None,
        on_double_click: Optional[Callable[[Dict[str, object]], None]] = None,
        on_add_click: Optional[Callable[[], None]] = None,
        on_clear_search: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(
            parent,
            fg_color=palette['surface'],
            border_color=palette['border'],
            border_width=1,
            corner_radius=12,
        )
        self._palette = palette
        self._on_select = on_select
        self._on_double_click = on_double_click
        self._on_add_click = on_add_click
        self._on_clear_search = on_clear_search

        self._all_items: List[Dict[str, object]] = []
        self._visible_items: List[Dict[str, object]] = []
        self._row_frames: List[ctk.CTkFrame] = []
        self._selected_id: Optional[str] = None
        self._query: str = ''
        self._loading: bool = False

        # Column header bar
        self._header = ctk.CTkFrame(
            self,
            fg_color=palette['surface_alt'],
            corner_radius=0,
            height=38,
        )
        self._header.pack(fill='x', padx=1, pady=(1, 0))
        self._header.pack_propagate(False)
        self._header.grid_columnconfigure(0, weight=1)
        self._header.grid_columnconfigure(1, minsize=120)
        self._header.grid_columnconfigure(2, minsize=185)

        ctk.CTkLabel(
            self._header, text='Nama Dokumen', text_color=palette['muted'],
            font=(FONT_UI, 11, 'bold'), anchor='w',
        ).grid(row=0, column=0, sticky='ew', padx=(16, 8), pady=8)

        ctk.CTkLabel(
            self._header, text='Ukuran Asli', text_color=palette['muted'],
            font=(FONT_UI, 11, 'bold'), anchor='e',
        ).grid(row=0, column=1, sticky='ew', padx=12, pady=8)

        ctk.CTkLabel(
            self._header, text='Status Verifikasi', text_color=palette['muted'],
            font=(FONT_UI, 11, 'bold'), anchor='w',
        ).grid(row=0, column=2, sticky='ew', padx=(12, 34), pady=8)

        # Divider
        ctk.CTkFrame(self, fg_color=palette['border'], height=1, corner_radius=0).pack(fill='x')

        # Scrollable body
        self._scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=palette['surface'],
            corner_radius=0,
            scrollbar_button_color=palette['scrollbar'],
            scrollbar_button_hover_color=palette['scrollbar_hover'],
        )
        self._scroll.pack(fill='both', expand=True, padx=2, pady=2)

    @property
    def visible_items(self) -> List[Dict[str, object]]:
        return list(self._visible_items)

    @property
    def selected_item(self) -> Optional[Dict[str, object]]:
        if not self._selected_id:
            return None
        for item in self._visible_items:
            if item['id'] == self._selected_id:
                return item
        return None

    @property
    def selected_path(self) -> Optional[Path]:
        item = self.selected_item
        return item['path'] if item else None

    def set_loading(self, loading: bool, message: str = 'Memverifikasi integritas dokumen...') -> None:
        self._loading = loading
        if loading:
            self._clear_rows()
            box = ctk.CTkFrame(self._scroll, fg_color='transparent')
            box.pack(expand=True, pady=56)
            bar = ctk.CTkProgressBar(
                box,
                width=220,
                height=6,
                mode='indeterminate',
                progress_color=self._palette['primary'],
                fg_color=self._palette['border'],
            )
            bar.pack(pady=(0, 12))
            bar.start()
            self._loading_bar = bar
            ctk.CTkLabel(
                box,
                text=message,
                text_color=self._palette['muted'],
                font=(FONT_UI, 12),
            ).pack()
        else:
            self._render()

    def set_items(self, items: List[Dict[str, object]]) -> None:
        self._loading = False
        self._all_items = list(items)
        if self._selected_id and not any(it['id'] == self._selected_id for it in self._all_items):
            self._selected_id = None
        self._render()

    def set_filter(self, query: str) -> None:
        self._query = query.strip().lower()
        if not self._loading:
            self._render()

    def select_by_id(self, item_id: Optional[str]) -> None:
        changed = item_id != self._selected_id
        self._selected_id = item_id
        self._update_row_styles()
        if changed and self._on_select:
            self._on_select(self.selected_item)

    def select_index(self, index: int) -> None:
        if 0 <= index < len(self._visible_items):
            self.select_by_id(str(self._visible_items[index]['id']))

    def move_selection(self, delta: int) -> None:
        if not self._visible_items:
            return
        ids = [str(it['id']) for it in self._visible_items]
        if self._selected_id in ids:
            idx = max(0, min(len(ids) - 1, ids.index(self._selected_id) + delta))
        else:
            idx = 0
        self.select_by_id(ids[idx])

    def _clear_rows(self) -> None:
        if hasattr(self, '_loading_bar') and self._loading_bar is not None:
            try:
                self._loading_bar.stop()
            except tk.TclError:
                pass
            self._loading_bar = None
        for child in self._scroll.winfo_children():
            child.destroy()
        self._row_frames.clear()

    def _render(self) -> None:
        self._clear_rows()
        p = self._palette

        if self._query:
            self._visible_items = [
                it for it in self._all_items
                if self._query in str(it['name']).lower()
                or self._query in str(it['status_label']).lower()
                or self._query in str(it['physical']).lower()
            ]
        else:
            self._visible_items = list(self._all_items)

        if not self._all_items:
            self._render_empty_state(
                title='Brankas masih kosong',
                subtitle='Tambahkan dokumen pertama Anda untuk dienkripsi secara lokal menggunakan AES-256-GCM.',
                cta_text='+ Tambah Dokumen',
                cta_cmd=self._on_add_click,
            )
            return

        if not self._visible_items:
            self._render_empty_state(
                title='Tidak ada dokumen yang cocok',
                subtitle=f'Tidak ditemukan dokumen untuk kata kunci "{self._query}".',
                cta_text='Reset Pencarian',
                cta_cmd=self._on_clear_search,
            )
            return

        for item in self._visible_items:
            row = self._build_row(item)
            self._row_frames.append(row)

        self._update_row_styles()

    def _render_empty_state(
        self,
        title: str,
        subtitle: str,
        cta_text: str,
        cta_cmd: Optional[Callable[[], None]],
    ) -> None:
        p = self._palette
        box = ctk.CTkFrame(self._scroll, fg_color='transparent')
        box.pack(expand=True, pady=48)

        badge = ctk.CTkLabel(
            box,
            text='[]',
            width=44,
            height=44,
            corner_radius=22,
            fg_color=p['primary_soft'],
            text_color=p['primary'],
            font=(FONT_MONO, 15, 'bold'),
        )
        badge.pack(pady=(0, 12))

        ctk.CTkLabel(
            box,
            text=title,
            text_color=p['ink'],
            font=(FONT_UI, 15, 'bold'),
        ).pack()

        ctk.CTkLabel(
            box,
            text=subtitle,
            text_color=p['muted'],
            font=(FONT_UI, 11),
            wraplength=380,
            justify='center',
        ).pack(pady=(6, 16))

        if cta_cmd:
            ctk.CTkButton(
                box,
                text=cta_text,
                height=36,
                corner_radius=9,
                fg_color=p['primary'],
                hover_color=p['primary_hover'],
                text_color=p['primary_fg'],
                font=(FONT_UI, 12, 'bold'),
                command=cta_cmd,
            ).pack()

    def _build_row(self, item: Dict[str, object]) -> ctk.CTkFrame:
        p = self._palette
        item_id = str(item['id'])
        valid = bool(item['valid'])

        row = ctk.CTkFrame(
            self._scroll,
            fg_color=p['surface'],
            corner_radius=8,
            border_width=1,
            border_color=p['surface'],
            height=48,
        )
        row.pack(fill='x', padx=4, pady=2)
        row.pack_propagate(False)
        row.grid_columnconfigure(0, weight=1)
        row.grid_columnconfigure(1, minsize=120)
        row.grid_columnconfigure(2, minsize=185)
        row._item_id = item_id  # type: ignore[attr-defined]

        # Truncate very long filenames gracefully
        raw_name = str(item['name'])
        display_name = raw_name if len(raw_name) <= 58 else raw_name[:55] + '...'

        name_wrap = ctk.CTkFrame(row, fg_color='transparent')
        name_wrap.grid(row=0, column=0, sticky='ew', padx=(8, 8), pady=6)

        accent_bar = ctk.CTkFrame(
            name_wrap,
            width=3,
            height=24,
            corner_radius=2,
            fg_color=p['surface'],
        )
        accent_bar.pack(side='left', padx=(0, 8))
        row._accent_bar = accent_bar  # type: ignore[attr-defined]

        ext = Path(raw_name).suffix.upper().lstrip('.')[:4] if valid else 'ERR'
        ext_badge = ctk.CTkLabel(
            name_wrap,
            text=ext or 'FILE',
            width=40,
            height=24,
            corner_radius=6,
            fg_color=p['primary_soft'] if valid else p['danger_bg'],
            text_color=p['badge_info_fg'] if valid else p['danger'],
            font=(FONT_MONO, 9, 'bold'),
        )
        ext_badge.pack(side='left', padx=(0, 10))

        name_lbl = ctk.CTkLabel(
            name_wrap,
            text=display_name,
            text_color=p['ink'] if valid else p['danger'],
            font=(FONT_UI, 12, 'bold' if not valid else 'normal'),
            anchor='w',
        )
        name_lbl.pack(side='left', fill='x', expand=True)

        size_lbl = ctk.CTkLabel(
            row,
            text=str(item['size']),
            text_color=p['muted'],
            font=(FONT_UI, 11),
            anchor='e',
        )
        size_lbl.grid(row=0, column=1, sticky='ew', padx=12)

        badge_wrap = ctk.CTkFrame(row, fg_color='transparent')
        badge_wrap.grid(row=0, column=2, sticky='w', padx=(12, 12))

        status_text = '✓  Valid' if valid else '✕  Gagal Verifikasi'
        status_pill = ctk.CTkLabel(
            badge_wrap,
            text=status_text,
            fg_color=p['success_bg'] if valid else p['danger_bg'],
            text_color=p['success'] if valid else p['danger'],
            corner_radius=999,
            font=(FONT_UI, 10, 'bold'),
            padx=10,
            pady=3,
        )
        status_pill.pack(anchor='w')

        def _on_click(_e=None) -> None:
            self.select_by_id(item_id)

        def _on_dbl(_e=None) -> None:
            self.select_by_id(item_id)
            if self._on_double_click:
                self._on_double_click(item)

        def _on_enter(_e=None) -> None:
            if self._selected_id != item_id:
                row.configure(fg_color=p['surface_hover'], border_color=p['surface_hover'])
                accent_bar.configure(fg_color=p['surface_hover'])

        def _on_leave(_e=None) -> None:
            if self._selected_id != item_id:
                row.configure(fg_color=p['surface'], border_color=p['surface'])
                accent_bar.configure(fg_color=p['surface'])

        for w in (row, name_wrap, accent_bar, ext_badge, name_lbl, size_lbl, badge_wrap, status_pill):
            w.bind('<Button-1>', _on_click)
            w.bind('<Double-Button-1>', _on_dbl)
            w.bind('<Enter>', _on_enter)
            w.bind('<Leave>', _on_leave)

        return row

    def _update_row_styles(self) -> None:
        p = self._palette
        for row in self._row_frames:
            is_sel = getattr(row, '_item_id', None) == self._selected_id
            row.configure(
                fg_color=p['surface_selected'] if is_sel else p['surface'],
                border_color=p['primary'] if is_sel else p['surface'],
            )
            bar = getattr(row, '_accent_bar', None)
            if bar is not None:
                bar.configure(fg_color=p['primary'] if is_sel else p['surface'])


class CiphertextModal(ctk.CTkToplevel):
    """Styled ciphertext preview dialog with lightweight progressive reveal."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: Dict[str, str],
        timers: TimerRegistry,
        physical_name: str,
        hex_lines: List[str],
        total_bytes: int,
        reduce_motion: bool = False,
        on_close: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._on_close = on_close
        self.title('Pratinjau Ciphertext — AES-256-GCM')
        self.geometry('760x430')
        self.minsize(620, 360)
        self.configure(fg_color=palette['bg'])
        self.transient(parent)
        self._timers = timers
        self._hex_full = '\n'.join(hex_lines)

        wrap = ctk.CTkFrame(self, fg_color='transparent')
        wrap.pack(fill='both', expand=True, padx=22, pady=20)

        ctk.CTkLabel(
            wrap,
            text='Bentuk Dokumen Terenkripsi (Ciphertext)',
            text_color=palette['ink'],
            font=(FONT_UI, 16, 'bold'),
            anchor='w',
        ).pack(anchor='w')

        meta = f'Nama fisik acak: {physical_name}   •   Ukuran berkas: {total_bytes:,} byte'
        ctk.CTkLabel(
            wrap,
            text=meta,
            text_color=palette['muted'],
            font=(FONT_UI, 11),
            anchor='w',
            wraplength=620,
        ).pack(anchor='w', pady=(4, 14))

        code_card = ctk.CTkFrame(
            wrap,
            fg_color=palette['code_bg'],
            border_color=palette['border'],
            border_width=1,
            corner_radius=10,
        )
        code_card.pack(fill='both', expand=True)

        self.textbox = ctk.CTkTextbox(
            code_card,
            fg_color='transparent',
            text_color=palette['code_fg'],
            font=(FONT_MONO, 12),
            wrap='none',
            activate_scrollbars=True,
        )
        self.textbox.pack(fill='both', expand=True, padx=10, pady=10)

        foot = ctk.CTkFrame(wrap, fg_color='transparent')
        foot.pack(fill='x', pady=(14, 0))

        ctk.CTkLabel(
            foot,
            text='Cuplikan 128 byte pertama setelah header AAD (format heksadesimal).',
            text_color=palette['muted'],
            font=(FONT_UI, 10),
        ).pack(side='left')

        btn_row = ctk.CTkFrame(foot, fg_color='transparent')
        btn_row.pack(side='right')

        self.copy_btn = ctk.CTkButton(
            btn_row,
            text='Salin Hex',
            width=96,
            height=34,
            corner_radius=8,
            fg_color=palette['secondary_bg'],
            hover_color=palette['secondary_hover'],
            text_color=palette['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self._copy_hex,
        )
        self.copy_btn.pack(side='left', padx=(0, 8))

        ctk.CTkButton(
            btn_row,
            text='Tutup',
            width=84,
            height=34,
            corner_radius=8,
            fg_color=palette['primary'],
            hover_color=palette['primary_hover'],
            text_color=palette['primary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self._close,
        ).pack(side='left')

        self.bind('<Escape>', lambda _e: self._close())
        self.protocol('WM_DELETE_WINDOW', self._close)
        self._reveal_lines(hex_lines, reduce_motion)

    def _close(self) -> None:
        if self._on_close:
            self._on_close()
        self.destroy()

    def _copy_hex(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self._hex_full)
        self.copy_btn.configure(text='Tersalin ✓')

    def _reveal_lines(self, lines: List[str], reduce_motion: bool) -> None:
        if reduce_motion or not lines:
            self.textbox.insert('1.0', self._hex_full)
            self.textbox.configure(state='disabled')
            return

        state = {'idx': 0}

        def _next() -> None:
            if not self.winfo_exists():
                return
            i = state['idx']
            if i < len(lines):
                prefix = '\n' if i > 0 else ''
                self.textbox.insert('end', prefix + lines[i])
                state['idx'] += 1
                self._timers.after(22, _next)
            else:
                self.textbox.configure(state='disabled')

        self._timers.after(15, _next)


class ConfirmExportDialog(ctk.CTkToplevel):
    """Explicit confirmation dialog for exporting unencrypted document copies."""

    def __init__(self, parent: tk.Misc, palette: Dict[str, str], doc_name: str) -> None:
        super().__init__(parent)
        self.result = False
        self.title('Konfirmasi Ekspor Dokumen')
        self.geometry('460x235')
        self.resizable(False, False)
        self.configure(fg_color=palette['bg'])
        self.transient(parent)
        self.grab_set()

        card = ctk.CTkFrame(
            self,
            fg_color=palette['surface'],
            border_color=palette['border'],
            border_width=1,
            corner_radius=12,
        )
        card.pack(fill='both', expand=True, padx=18, pady=18)

        inner = ctk.CTkFrame(card, fg_color='transparent')
        inner.pack(fill='both', expand=True, padx=20, pady=18)

        ctk.CTkLabel(
            inner,
            text='Dokumen Terverifikasi Valid',
            text_color=palette['ink'],
            font=(FONT_UI, 15, 'bold'),
            anchor='w',
        ).pack(anchor='w')

        ctk.CTkLabel(
            inner,
            text=f'Simpan salinan asli "{doc_name}" ke luar brankas?\n\nPerhatian: Salinan hasil dekripsi tidak lagi terenkripsi. Pastikan Anda menyimpannya di lokasi yang aman.',
            text_color=palette['muted'],
            font=(FONT_UI, 11),
            anchor='w',
            justify='left',
            wraplength=380,
        ).pack(anchor='w', pady=(8, 18))

        btns = ctk.CTkFrame(inner, fg_color='transparent')
        btns.pack(fill='x', side='bottom')

        ctk.CTkButton(
            btns,
            text='Batal',
            width=96,
            height=36,
            corner_radius=8,
            fg_color=palette['secondary_bg'],
            hover_color=palette['secondary_hover'],
            text_color=palette['secondary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self._cancel,
        ).pack(side='right')

        ctk.CTkButton(
            btns,
            text='Simpan Salinan',
            width=136,
            height=36,
            corner_radius=8,
            fg_color=palette['primary'],
            hover_color=palette['primary_hover'],
            text_color=palette['primary_fg'],
            font=(FONT_UI, 11, 'bold'),
            command=self._confirm,
        ).pack(side='right', padx=(0, 8))

        self.bind('<Escape>', lambda _e: self._cancel())
        self.bind('<Return>', lambda _e: self._confirm())
        self.protocol('WM_DELETE_WINDOW', self._cancel)

    def _confirm(self) -> None:
        self.result = True
        self.destroy()

    def _cancel(self) -> None:
        self.result = False
        self.destroy()
