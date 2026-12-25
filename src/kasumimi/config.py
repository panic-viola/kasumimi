"""Конфигурация, цветовые токены дизайн-системы «Kasumi Indigo & Peach Fuzz» и константы."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
DEFAULT_DB_PATH = Path.home() / ".kasumimi" / "kasumimi.db"


PALETTES: dict[str, dict[str, str]] = {
    "kasumi_dark": {
        "name": "Kasumi Indigo (Тёмная)",
        "bg": "#0F172A",
        "surface": "#1E293B",
        "surface_alt": "#273549",
        "accent": "#FDBA74",       # Peach Fuzz
        "indigo": "#6366F1",       # Kasumi Indigo
        "health": "#10B981",       # Mint Green (8.6:1 AAA)
        "warning": "#F59E0B",
        "danger": "#EF4444",
        "text": "#F8FAFC",
        "text_muted": "#94A3B8",
        "border": "#334155",
    },
    "kasumi_light": {
        "name": "Peach Daylight (Светлая)",
        "bg": "#F8FAFC",
        "surface": "#FFFFFF",
        "surface_alt": "#F1F5F9",
        "accent": "#EA580C",
        "indigo": "#4F46E5",
        "health": "#059669",
        "warning": "#D97706",
        "danger": "#DC2626",
        "text": "#0F172A",
        "text_muted": "#475569",
        "border": "#CBD5E1",
    },
    "zen_slate": {
        "name": "Zen Slate (Минимализм)",
        "bg": "#111827",
        "surface": "#1F2937",
        "surface_alt": "#374151",
        "accent": "#A78BFA",
        "indigo": "#818CF8",
        "health": "#34D399",
        "warning": "#FBBF24",
        "danger": "#F87171",
        "text": "#F9FAFB",
        "text_muted": "#9CA3AF",
        "border": "#4B5563",
    },
}


@dataclass
class AppConfig:
    """Пользовательские настройки приложения Kasumimi."""

    palette: str = "kasumi_dark"
    work_minutes: int = 25
    micro_break_seconds: int = 20
    short_break_minutes: int = 5
    long_break_minutes: int = 15
    rule_20_20_20_minutes: int = 20
    snooze_minutes: int = 5
    overlay_opacity: float = 0.92
    overlay_size: int = 120
    sound_enabled: bool = True
    sound_volume: int = 45
    dnd_enabled: bool = False
    camera_enabled: bool = True
    camera_index: int = 0
    min_lux_threshold: float = 50.0
    hotkey_hub: str = "Win+Shift+K"
    water_interval_minutes: int = 45
    air_interval_minutes: int = 90
    license_key: str = ""
    extra: dict[str, str] = field(default_factory=dict)

    def current_palette(self) -> dict[str, str]:
        return PALETTES.get(self.palette, PALETTES["kasumi_dark"])
