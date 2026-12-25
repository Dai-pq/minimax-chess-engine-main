"""UI v3.0 design system: layered dark palette, 5 board themes, geometry, and font cache."""

import pygame as p

# Screen & Board Geometry (1002 x 712 — crisp desktop layout, fits 768p/1080p cleanly)
OUTER_PAD = 12
EVAL_BAR_WIDTH = 32
PLAYER_BAR_HEIGHT = 48
BOARD_GAP = 8
BOARD_SIZE = 576  # 8 * 72px
SQ_SIZE = BOARD_SIZE // 8
PIECE_DRAW_SIZE = 62  # ~7% breathing padding inside each 72px square
PANEL_WIDTH = 356

EVAL_X = OUTER_PAD
BOARD_X = OUTER_PAD + EVAL_BAR_WIDTH + 12
BOARD_Y = OUTER_PAD + PLAYER_BAR_HEIGHT + BOARD_GAP
PANEL_X = BOARD_X + BOARD_SIZE + 14

SCREEN_WIDTH = PANEL_X + PANEL_WIDTH
SCREEN_HEIGHT = BOARD_Y + BOARD_SIZE + BOARD_GAP + PLAYER_BAR_HEIGHT + OUTER_PAD
MAX_FPS = 60

# Layered Dark Theme Palette (High Contrast & Visual Depth)
BG = p.Color("#0f1218")
SURFACE = p.Color("#161b24")
PANEL = p.Color("#171c26")
CARD = p.Color("#202736")
CARD_ALT = p.Color("#1b212e")
CARD_HOVER = p.Color("#2b3448")
CARD_ACTIVE = p.Color("#293856")
BORDER = p.Color("#2e384b")
BORDER_BRIGHT = p.Color("#4a5b78")

WHITE = p.Color("#f1f5f9")
TEXT_PRIMARY = p.Color("#f1f5f9")
TEXT_SECONDARY = p.Color("#cbd5e1")
MUTED = p.Color("#94a3b8")

ACCENT = p.Color("#3b82f6")
ACCENT_HOVER = p.Color("#60a5fa")
ACCENT_DARK = p.Color("#1e3a8a")
SUCCESS = p.Color("#22c55e")
SUCCESS_DARK = p.Color("#166534")
DANGER = p.Color("#ef4444")
DANGER_SOFT = p.Color("#7f1d1d")
GOLD = p.Color("#f59e0b")
SILVER = p.Color("#cbd5e1")
BRONZE = p.Color("#d97706")
HINT_COLOR = (245, 185, 66, 205)

# 5 Curated Board Themes: (name, light_sq, dark_sq, last_move_rgba)
BOARD_THEMES = [
    ("Classic", p.Color("#f0d9b5"), p.Color("#b58863"), (246, 232, 102, 130)),
    ("Emerald", p.Color("#eeeed2"), p.Color("#769656"), (245, 245, 100, 135)),
    ("Slate", p.Color("#dee3e6"), p.Color("#8ca2ad"), (125, 185, 255, 135)),
    ("Midnight", p.Color("#cbd5e1"), p.Color("#4b6584"), (96, 165, 250, 140)),
    ("Walnut", p.Color("#e6ccb2"), p.Color("#8d6245"), (245, 200, 90, 135)),
]

_FONT_CACHE: dict[tuple[int, bool, bool], p.font.Font] = {}


def get_font(size: int, bold: bool = False, mono: bool = False) -> p.font.Font:
    """Return a cached crisp system font (Semibold fallback prevents ultra-thin rendering)."""
    key = (size, bold, mono)
    font = _FONT_CACHE.get(key)
    if font is None:
        if mono:
            font = p.font.SysFont("Consolas,Cascadia Mono,DejaVu Sans Mono,Courier New", size, bold=bold)
        elif bold:
            font = p.font.SysFont("Segoe UI,DejaVu Sans,Verdana,Arial", size, bold=True)
        else:
            # Prefer Segoe UI Semibold on Windows for crisp readability on dark surfaces
            font = p.font.SysFont("Segoe UI Semibold,Segoe UI,DejaVu Sans,Verdana", size, bold=False)
        _FONT_CACHE[key] = font
    return font


def clear_font_cache():
    _FONT_CACHE.clear()
