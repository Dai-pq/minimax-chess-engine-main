"""UI theme constants, board color palettes, and cached font loader."""

import pygame as p

# Screen geometry
EVAL_BAR_WIDTH = 28
BOARD_MARGIN_Y = 28  # Top & bottom strips for captured pieces
BOARD_SIZE = 576     # 8 * 72px squares
SQ_SIZE = BOARD_SIZE // 8
PANEL_WIDTH = 340

BOARD_X = EVAL_BAR_WIDTH
BOARD_Y = BOARD_MARGIN_Y

SCREEN_WIDTH = EVAL_BAR_WIDTH + BOARD_SIZE + PANEL_WIDTH
SCREEN_HEIGHT = BOARD_SIZE + 2 * BOARD_MARGIN_Y
MAX_FPS = 60

# Core UI palette
BG = p.Color("#16181e")
PANEL = p.Color("#1f232c")
CARD = p.Color("#2a2f3b")
CARD_HOVER = p.Color("#363d4d")
BORDER = p.Color("#485063")
WHITE = p.Color("#f5f7fa")
MUTED = p.Color("#a8b0c0")
ACCENT = p.Color("#4f8cff")
ACCENT_HOVER = p.Color("#6aa0ff")
SUCCESS = p.Color("#4caf70")
DANGER = p.Color("#e05353")
GOLD = p.Color("#eab84d")
HINT_COLOR = p.Color("#f5b942")

# Selectable board themes: (name, light_sq, dark_sq, last_move_highlight)
BOARD_THEMES = [
    ("Classic", p.Color("#f0d9b5"), p.Color("#b58863"), p.Color(246, 232, 102, 125)),
    ("Slate", p.Color("#dee3e6"), p.Color("#8ca2ad"), p.Color(155, 199, 255, 130)),
    ("Emerald", p.Color("#eeeed2"), p.Color("#769656"), p.Color(246, 246, 105, 130)),
]

_FONT_CACHE: dict[tuple[int, bool], p.font.Font] = {}


def get_font(size: int, bold: bool = False) -> p.font.Font:
    """Return a cached Pygame SysFont so fonts are never recreated per frame."""
    key = (size, bold)
    font = _FONT_CACHE.get(key)
    if font is None:
        font = p.font.SysFont("Segoe UI,Verdana,DejaVu Sans,Arial", size, bold=bold)
        _FONT_CACHE[key] = font
    return font


def clear_font_cache():
    _FONT_CACHE.clear()
