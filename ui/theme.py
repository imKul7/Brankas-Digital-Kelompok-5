"""Design tokens, color palettes, typography, preferences, and password strength estimation."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

PALETTES: Dict[str, Dict[str, str]] = {
    'light': {
        'mode': 'light',
        'bg': '#F4F7FB',
        'surface': '#FFFFFF',
        'surface_alt': '#F8FAFC',
        'surface_hover': '#EFF6FF',
        'surface_selected': '#DBEAFE',
        'header_bg': '#0F172A',
        'header_fg': '#FFFFFF',
        'header_muted': '#94A3B8',
        'header_pill_bg': '#1E293B',
        'header_btn_bg': '#1E293B',
        'header_btn_hover': '#334155',
        'navy': '#0F172A',
        'ink': '#0F172A',
        'ink_secondary': '#334155',
        'muted': '#64748B',
        'border': '#E2E8F0',
        'border_strong': '#CBD5E1',
        'primary': '#2563EB',
        'primary_hover': '#1D4ED8',
        'primary_soft': '#EFF6FF',
        'badge_info_fg': '#1D4ED8',
        'primary_fg': '#FFFFFF',
        'secondary_bg': '#F1F5F9',
        'secondary_hover': '#E2E8F0',
        'secondary_fg': '#0F172A',
        'input_bg': '#FFFFFF',
        'input_border': '#CBD5E1',
        'input_focus': '#2563EB',
        'success': '#15803D',
        'success_bg': '#DCFCE7',
        'success_border': '#86EFAC',
        'danger': '#B91C1C',
        'danger_bg': '#FEE2E2',
        'danger_border': '#FCA5A5',
        'warning': '#B45309',
        'warning_bg': '#FEF3C7',
        'warning_border': '#FCD34D',
        'code_bg': '#F1F5F9',
        'code_fg': '#0F172A',
        'scrollbar': '#CBD5E1',
        'scrollbar_hover': '#94A3B8',
        'shadow_border': '#DCE4F0',
    },
    'dark': {
        'mode': 'dark',
        'bg': '#0B1220',
        'surface': '#111C2E',
        'surface_alt': '#16233A',
        'surface_hover': '#1B2B46',
        'surface_selected': '#1E3A5F',
        'header_bg': '#080E1A',
        'header_fg': '#F8FAFC',
        'header_muted': '#94A3B8',
        'header_pill_bg': '#16233A',
        'header_btn_bg': '#16233A',
        'header_btn_hover': '#223352',
        'navy': '#F8FAFC',
        'ink': '#F8FAFC',
        'ink_secondary': '#E2E8F0',
        'muted': '#A8B8CF',
        'border': '#243550',
        'border_strong': '#364D73',
        'primary': '#2563EB',
        'primary_hover': '#3B82F6',
        'primary_soft': '#172554',
        'badge_info_fg': '#93C5FD',
        'primary_fg': '#FFFFFF',
        'secondary_bg': '#192842',
        'secondary_hover': '#24385B',
        'secondary_fg': '#F1F5F9',
        'input_bg': '#0D1626',
        'input_border': '#2F4366',
        'input_focus': '#60A5FA',
        'success': '#4ADE80',
        'success_bg': '#0E3323',
        'success_border': '#166534',
        'danger': '#FCA5A5',
        'danger_bg': '#3B151B',
        'danger_border': '#991B1B',
        'warning': '#FCD34D',
        'warning_bg': '#35260C',
        'warning_border': '#92400E',
        'code_bg': '#09101D',
        'code_fg': '#E2E8F0',
        'scrollbar': '#334B70',
        'scrollbar_hover': '#4B6794',
        'shadow_border': '#223452',
    },
}

FONT_UI = 'Segoe UI'
FONT_MONO = 'Consolas'


def get_palette(mode: str) -> Dict[str, str]:
    return PALETTES['dark' if mode == 'dark' else 'light']


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip('#')
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return f'#{r:02x}{g:02x}{b:02x}'


def _prefs_path() -> Path:
    appdata = os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_CONFIG_HOME')
    if appdata:
        return Path(appdata) / 'BrankasDigitalK5' / 'ui_prefs.json'
    return Path.home() / '.brankas_digital_k5_prefs.json'


def load_prefs(path: Path | None = None) -> Dict[str, object]:
    """Load non-sensitive UI & audio preferences (never passwords or vault paths)."""
    defaults: Dict[str, object] = {
        'theme': 'light',
        'reduce_motion': False,
        'sound_enabled': True,
        'sound_volume': 0.28,
    }
    target = path or _prefs_path()
    try:
        if target.is_file():
            raw = json.loads(target.read_text(encoding='utf-8'))
            if isinstance(raw, dict):
                theme = raw.get('theme')
                if theme in ('light', 'dark'):
                    defaults['theme'] = theme
                if isinstance(raw.get('reduce_motion'), bool):
                    defaults['reduce_motion'] = raw['reduce_motion']
                if isinstance(raw.get('sound_enabled'), bool):
                    defaults['sound_enabled'] = raw['sound_enabled']
                vol = raw.get('sound_volume')
                if isinstance(vol, (int, float)) and not isinstance(vol, bool):
                    defaults['sound_volume'] = max(0.0, min(1.0, float(vol)))
    except (OSError, ValueError, TypeError):
        pass
    return defaults


def save_prefs(
    theme: str,
    reduce_motion: bool,
    path: Path | None = None,
    sound_enabled: bool = True,
    sound_volume: float = 0.28,
) -> None:
    """Persist only non-sensitive UI & audio preferences (never passwords or vault paths)."""
    target = path or _prefs_path()
    payload = {
        'theme': 'dark' if theme == 'dark' else 'light',
        'reduce_motion': bool(reduce_motion),
        'sound_enabled': bool(sound_enabled),
        'sound_volume': round(max(0.0, min(1.0, float(sound_volume))), 3),
    }
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    except OSError:
        pass


def estimate_password_strength(password: str) -> Dict[str, object]:
    """Estimate password strength for visual guidance only (does not replace policy)."""
    length = len(password)
    has_lower = bool(re.search(r'[a-z]', password))
    has_upper = bool(re.search(r'[A-Z]', password))
    has_digit = bool(re.search(r'\d', password))
    has_symbol = bool(re.search(r'[^A-Za-z0-9]', password))
    variety = sum([has_lower, has_upper, has_digit, has_symbol])

    if length == 0:
        score = 0
        label = 'Belum diisi'
        color_key = 'muted'
    elif length < 8:
        score = 1
        label = 'Estimasi: sangat lemah'
        color_key = 'danger'
    elif length < 12:
        score = 2
        label = 'Estimasi: kurang panjang (min. 12)'
        color_key = 'warning'
    else:
        if length >= 16 and variety >= 3:
            score = 4
            label = 'Estimasi: tinggi (tetap jaga kerahasiaan)'
            color_key = 'success'
        elif variety >= 3 or length >= 14:
            score = 3
            label = 'Estimasi: baik'
            color_key = 'success'
        else:
            score = 2
            label = 'Estimasi: cukup (tambah variasi karakter)'
            color_key = 'warning'

    checks: List[Tuple[str, bool]] = [
        ('Min. 12 karakter', length >= 12),
        ('Huruf besar & kecil', has_lower and has_upper),
        ('Angka', has_digit),
        ('Simbol', has_symbol),
    ]
    return {
        'score': score,
        'progress': score / 4.0,
        'label': label,
        'color_key': color_key,
        'checks': checks,
    }
