"""Upgraded UI v3.0 widgets: Player Bars, Smooth Eval Bar, AA Arrows, Promotion Card, Keycaps, Swatches."""

import math
import pygame as p

from ai.search import CHECKMATE, MATE_THRESHOLD
from ui.icons import get_icon
from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
    BG,
    BORDER,
    BORDER_BRIGHT,
    CARD,
    CARD_ACTIVE,
    CARD_HOVER,
    DANGER,
    DANGER_SOFT,
    GOLD,
    MUTED,
    SURFACE,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WHITE,
    get_font,
)

PIECE_MAT_VALUE = {"p": 1, "N": 3, "B": 3, "R": 5, "Q": 9}
STARTING_COUNTS = {"p": 8, "N": 2, "B": 2, "R": 2, "Q": 1}
PROMO_NAMES_VI = {"Q": "Hậu", "R": "Xe", "B": "Tượng", "N": "Mã"}

_LEGAL_DOT_CACHE: dict[int, p.Surface] = {}
_CAPTURE_RING_CACHE: dict[int, p.Surface] = {}
_HERO_BG_CACHE: dict[tuple[int, int], p.Surface] = {}


def clear_widget_caches():
    _LEGAL_DOT_CACHE.clear()
    _CAPTURE_RING_CACHE.clear()
    _HERO_BG_CACHE.clear()


def draw_text(
    screen,
    text,
    size: int,
    color,
    center=None,
    pos=None,
    right_pos=None,
    midleft=None,
    midright=None,
    bold: bool = False,
    mono: bool = False,
) -> p.Rect:
    font = get_font(size, bold=bold, mono=mono)
    img = font.render(str(text), True, color)
    rect = img.get_rect()
    if center is not None:
        rect.center = center
    elif midleft is not None:
        rect.midleft = midleft
    elif midright is not None:
        rect.midright = midright
    elif right_pos is not None:
        rect.topright = right_pos
    elif pos is not None:
        rect.topleft = pos
    screen.blit(img, rect)
    return rect


def draw_shadow(screen, rect: p.Rect, radius: int = 12, offset_y: int = 5, spread: int = 6, alpha: int = 70):
    """Draw a soft multi-layer drop shadow beneath a floating card or modal."""
    for layer in range(3, 0, -1):
        pad = int(spread * layer / 3)
        s_rect = p.Rect(0, 0, rect.width + pad * 2, rect.height + pad * 2)
        surf = p.Surface((s_rect.width, s_rect.height), p.SRCALPHA)
        layer_alpha = max(12, alpha // (layer + 1))
        p.draw.rect(surf, (0, 0, 0, layer_alpha), s_rect, border_radius=radius + pad // 2)
        screen.blit(surf, (rect.x - pad, rect.y - pad + offset_y))


def draw_hero_background(screen):
    """Draw a subtle tiled chess pattern + radial blue ambient glow for menu screens (cached)."""
    w, h = screen.get_size()
    key = (w, h)
    bg = _HERO_BG_CACHE.get(key)
    if bg is None:
        bg = p.Surface((w, h))
        bg.fill(BG)
        # Subtle geometric chess grid in background
        tile = 56
        grid_surf = p.Surface((w, h), p.SRCALPHA)
        for r in range(h // tile + 2):
            for c in range(w // tile + 2):
                if (r + c) % 2 == 0:
                    p.draw.rect(grid_surf, (255, 255, 255, 5), p.Rect(c * tile, r * tile, tile, tile))
        bg.blit(grid_surf, (0, 0))

        # Soft radial blue ambient glow at top-center
        glow = p.Surface((w, h), p.SRCALPHA)
        cx, cy = w // 2, int(h * 0.24)
        for radius in range(320, 20, -18):
            a = int(14 * (1.0 - radius / 340.0))
            if a > 0:
                p.draw.circle(glow, (59, 130, 246, a), (cx, cy), radius)
        bg.blit(glow, (0, 0))
        _HERO_BG_CACHE[key] = bg

    screen.blit(bg, (0, 0))


def build_mini_piece_surface(raw_img: p.Surface, piece_code: str, size: int = 20) -> p.Surface:
    """
    Create a crisp mini sprite for captured pieces strip.
    Adds a subtle light halo behind black pieces so they stay 100% legible on dark backgrounds.
    """
    scaled = p.transform.smoothscale(raw_img, (size, size))
    if piece_code.startswith("w"):
        return scaled

    # Build a soft 1px light outline/halo from the piece alpha mask
    out = p.Surface((size + 2, size + 2), p.SRCALPHA)
    mask = p.mask.from_surface(scaled, 40)
    halo = mask.to_surface(setcolor=(215, 224, 240, 155), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        out.blit(halo, (1 + dx, 1 + dy))
    out.blit(scaled, (1, 1))
    return out


def draw_button(
    screen,
    rect: p.Rect,
    text: str,
    selected: bool = False,
    danger: bool = False,
    ghost: bool = False,
    ghost_danger: bool = False,
    disabled: bool = False,
    font_size: int = 15,
    icon_name: str | None = None,
    subtitle: str | None = None,
    radius: int = 9,
) -> bool:
    """Draw a modern button with optional icon & subtitle; returns True if hovered."""
    mouse = p.mouse.get_pos()
    hovered = (not disabled) and rect.collidepoint(mouse)

    if disabled:
        bg_col = p.Color("#181d27")
        border_col = p.Color("#252d3c")
        txt_col = p.Color("#576278")
    elif danger:
        bg_col = p.Color("#f87171") if hovered else DANGER
        border_col = p.Color("#fca5a5") if hovered else DANGER
        txt_col = WHITE
    elif ghost_danger:
        bg_col = DANGER_SOFT if hovered else SURFACE
        border_col = DANGER if hovered else BORDER
        txt_col = p.Color("#fca5a5") if hovered else TEXT_SECONDARY
    elif ghost:
        bg_col = CARD_HOVER if hovered else SURFACE
        border_col = BORDER_BRIGHT if hovered else BORDER
        txt_col = WHITE if hovered else TEXT_SECONDARY
    elif selected:
        bg_col = ACCENT_HOVER if hovered else ACCENT
        border_col = p.Color("#93c5fd") if hovered else ACCENT_HOVER
        txt_col = WHITE
    elif hovered:
        bg_col = CARD_HOVER
        border_col = BORDER_BRIGHT
        txt_col = WHITE
    else:
        bg_col = CARD
        border_col = BORDER
        txt_col = TEXT_PRIMARY

    if selected and not disabled:
        draw_shadow(screen, rect, radius=radius, offset_y=3, spread=4, alpha=55)

    p.draw.rect(screen, bg_col, rect, border_radius=radius)
    p.draw.rect(screen, border_col, rect, 1, border_radius=radius)

    if subtitle:
        draw_text(
            screen, text, font_size, txt_col,
            center=(rect.centerx, rect.centery - 9), bold=True,
        )
        sub_col = p.Color("#dbeafe") if selected else MUTED
        draw_text(
            screen, subtitle, max(10, font_size - 3), sub_col,
            center=(rect.centerx, rect.centery + 10),
        )
    elif icon_name:
        ico_sz = max(14, font_size + 2)
        ico = get_icon(icon_name, ico_sz, txt_col)
        font = get_font(font_size, bold=True)
        txt_surf = font.render(text, True, txt_col)
        gap = 8
        total_w = ico_sz + gap + txt_surf.get_width()
        start_x = rect.centerx - total_w // 2
        screen.blit(ico, (start_x, rect.centery - ico_sz // 2))
        screen.blit(txt_surf, (start_x + ico_sz + gap, rect.centery - txt_surf.get_height() // 2))
    else:
        draw_text(screen, text, font_size, txt_col, center=rect.center, bold=True)

    return hovered


def draw_icon_button(
    screen,
    rect: p.Rect,
    icon_name: str,
    label: str = "",
    active: bool = False,
    disabled: bool = False,
    icon_size: int = 16,
) -> bool:
    """Compact icon button for toolbars & replay controls; returns True if hovered."""
    mouse = p.mouse.get_pos()
    hovered = (not disabled) and rect.collidepoint(mouse)

    if disabled:
        bg_col = p.Color("#181d27")
        border_col = p.Color("#252d3c")
        fg_col = p.Color("#4e596e")
    elif active:
        bg_col = ACCENT_HOVER if hovered else ACCENT
        border_col = ACCENT_HOVER
        fg_col = WHITE
    elif hovered:
        bg_col = CARD_HOVER
        border_col = BORDER_BRIGHT
        fg_col = WHITE
    else:
        bg_col = CARD
        border_col = BORDER
        fg_col = TEXT_SECONDARY

    p.draw.rect(screen, bg_col, rect, border_radius=8)
    p.draw.rect(screen, border_col, rect, 1, border_radius=8)

    ico = get_icon(icon_name, icon_size, fg_col)
    if label:
        font = get_font(12, bold=True)
        txt_surf = font.render(label, True, fg_col)
        gap = 6
        total_w = icon_size + gap + txt_surf.get_width()
        sx = rect.centerx - total_w // 2
        screen.blit(ico, (sx, rect.centery - icon_size // 2))
        screen.blit(txt_surf, (sx + icon_size + gap, rect.centery - txt_surf.get_height() // 2))
    else:
        screen.blit(ico, (rect.centerx - icon_size // 2, rect.centery - icon_size // 2))
    return hovered


def draw_theme_swatch(screen, rect: p.Rect, name: str, light_col, dark_col, selected: bool) -> bool:
    """Draw a board theme selector card featuring a 2x2 miniature chessboard preview."""
    mouse = p.mouse.get_pos()
    hovered = rect.collidepoint(mouse)

    bg_col = CARD_ACTIVE if selected else (CARD_HOVER if hovered else CARD)
    border_col = ACCENT if selected else (BORDER_BRIGHT if hovered else BORDER)
    p.draw.rect(screen, bg_col, rect, border_radius=9)
    p.draw.rect(screen, border_col, rect, 2 if selected else 1, border_radius=9)

    # Mini 2x2 board preview on the left
    sw = 14
    sx = rect.x + 12
    sy = rect.centery - sw
    p.draw.rect(screen, light_col, p.Rect(sx, sy, sw, sw))
    p.draw.rect(screen, dark_col, p.Rect(sx + sw, sy, sw, sw))
    p.draw.rect(screen, dark_col, p.Rect(sx, sy + sw, sw, sw))
    p.draw.rect(screen, light_col, p.Rect(sx + sw, sy + sw, sw, sw))
    p.draw.rect(screen, p.Color("#0f1218"), p.Rect(sx, sy, sw * 2, sw * 2), 1)

    draw_text(
        screen,
        name,
        13,
        WHITE if (selected or hovered) else TEXT_SECONDARY,
        midleft=(sx + sw * 2 + 10, rect.centery),
        bold=selected,
    )
    return hovered


def draw_keycap(screen, pos: tuple[int, int], key_text: str) -> int:
    """Draw a 3D-styled keyboard keycap badge and return its width."""
    font = get_font(12, bold=True, mono=True)
    txt = font.render(key_text, True, WHITE)
    w = max(32, txt.get_width() + 16)
    h = 26
    r = p.Rect(pos[0], pos[1], w, h)
    # Bottom bevel edge
    p.draw.rect(screen, p.Color("#0b0e14"), p.Rect(r.x, r.y + 2, r.width, r.height), border_radius=6)
    p.draw.rect(screen, p.Color("#2b3448"), r, border_radius=6)
    p.draw.rect(screen, BORDER_BRIGHT, r, 1, border_radius=6)
    screen.blit(txt, txt.get_rect(center=r.center))
    return w


def draw_eval_bar(screen, rect: p.Rect, display_ratio: float, score_cp: int, flipped: bool = False):
    """Draw a rounded vertical evaluation bar with smooth interpolated ratio and crisp label."""
    ratio = max(0.04, min(0.96, display_ratio))
    white_h = int(rect.height * ratio)
    black_h = rect.height - white_h

    dark_col = p.Color("#282e3b")
    light_col = p.Color("#edf2f7")

    # Render into rounded mask for crisp rounded corners
    bar_surf = p.Surface((rect.width, rect.height), p.SRCALPHA)
    if not flipped:
        p.draw.rect(bar_surf, dark_col, p.Rect(0, 0, rect.width, black_h), border_top_left_radius=6, border_top_right_radius=6)
        p.draw.rect(bar_surf, light_col, p.Rect(0, black_h, rect.width, white_h), border_bottom_left_radius=6, border_bottom_right_radius=6)
    else:
        p.draw.rect(bar_surf, light_col, p.Rect(0, 0, rect.width, white_h), border_top_left_radius=6, border_top_right_radius=6)
        p.draw.rect(bar_surf, dark_col, p.Rect(0, white_h, rect.width, black_h), border_bottom_left_radius=6, border_bottom_right_radius=6)

    # Center equilibrium tick
    mid_y = rect.height // 2
    p.draw.line(bar_surf, ACCENT, (2, mid_y), (rect.width - 3, mid_y), 2)
    p.draw.rect(bar_surf, BORDER_BRIGHT, p.Rect(0, 0, rect.width, rect.height), 1, border_radius=6)
    screen.blit(bar_surf, rect.topleft)

    # Score text
    if abs(score_cp) >= MATE_THRESHOLD:
        plies_to_mate = max(1, CHECKMATE - abs(score_cp))
        moves_to_mate = (plies_to_mate + 1) // 2
        label = f"M{moves_to_mate}"
    else:
        val = abs(score_cp) / 100.0
        label = f"{val:.1f}" if val < 10 else f"{int(val)}"

    white_winning = score_cp >= 0
    txt_col = p.Color("#11141a") if white_winning else WHITE
    if (white_winning and not flipped) or ((not white_winning) and flipped):
        draw_text(screen, label, 10, txt_col, center=(rect.centerx, rect.bottom - 12), bold=True, mono=True)
    else:
        draw_text(screen, label, 10, txt_col, center=(rect.centerx, rect.y + 12), bold=True, mono=True)


def compute_eval_target_ratio(score_cp: int) -> float:
    if abs(score_cp) >= MATE_THRESHOLD:
        return 0.96 if score_cp > 0 else 0.04
    clamped = max(-1500, min(1500, score_cp))
    return max(0.05, min(0.95, 1.0 / (1.0 + math.exp(-clamped / 320.0))))


def draw_arrow(screen, start_px: tuple[int, int], end_px: tuple[int, int], color=(245, 185, 66, 205)):
    """Draw a 2x-supersampled anti-aliased translucent tactical arrow."""
    x1, y1 = start_px
    x2, y2 = end_px
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 6:
        return

    min_x = int(min(x1, x2)) - 28
    min_y = int(min(y1, y2)) - 28
    w = int(abs(dx)) + 56
    h = int(abs(dy)) + 56

    # Render at 2x resolution for silky smooth edges
    hi = p.Surface((w * 2, h * 2), p.SRCALPHA)
    lx1, ly1 = (x1 - min_x) * 2, (y1 - min_y) * 2
    lx2, ly2 = (x2 - min_x) * 2, (y2 - min_y) * 2
    ux, uy = dx / dist, dy / dist

    head_len = 46
    head_w = 28
    shaft_w = 14
    sx_end = lx2 - ux * head_len
    sy_end = ly2 - uy * head_len

    # Shaft polygon (cleaner than draw.line at thick widths)
    px_off, py_off = -uy * (shaft_w / 2), ux * (shaft_w / 2)
    shaft_pts = [
        (lx1 + px_off, ly1 + py_off),
        (lx1 - px_off, ly1 - py_off),
        (sx_end - px_off, sy_end - py_off),
        (sx_end + px_off, sy_end + py_off),
    ]
    p.draw.polygon(hi, color, shaft_pts)
    p.draw.circle(hi, color, (int(lx1), int(ly1)), shaft_w // 2)

    # Arrowhead
    left = (sx_end - uy * head_w, sy_end + ux * head_w)
    right = (sx_end + uy * head_w, sy_end - ux * head_w)
    p.draw.polygon(hi, color, [(lx2, ly2), left, right])

    smooth = p.transform.smoothscale(hi, (w, h))
    screen.blit(smooth, (min_x, min_y))


def get_legal_dot_surface(sq_size: int) -> p.Surface:
    surf = _LEGAL_DOT_CACHE.get(sq_size)
    if surf is None:
        s = sq_size * 2
        hi = p.Surface((s, s), p.SRCALPHA)
        p.draw.circle(hi, (15, 20, 30, 82), (s // 2, s // 2), int(s * 0.16))
        surf = p.transform.smoothscale(hi, (sq_size, sq_size))
        _LEGAL_DOT_CACHE[sq_size] = surf
    return surf


def get_capture_ring_surface(sq_size: int) -> p.Surface:
    surf = _CAPTURE_RING_CACHE.get(sq_size)
    if surf is None:
        s = sq_size * 2
        hi = p.Surface((s, s), p.SRCALPHA)
        p.draw.circle(hi, (15, 20, 30, 92), (s // 2, s // 2), int(s * 0.45), int(s * 0.085))
        surf = p.transform.smoothscale(hi, (sq_size, sq_size))
        _CAPTURE_RING_CACHE[sq_size] = surf
    return surf


def compute_captured_and_material(board):
    """Return (captured_by_white, captured_by_black, white_material_diff)."""
    present_w = {k: 0 for k in STARTING_COUNTS}
    present_b = {k: 0 for k in STARTING_COUNTS}
    for row in board:
        for sq in row:
            if sq == "--" or sq[1] == "K":
                continue
            if sq[0] == "w":
                present_w[sq[1]] = present_w.get(sq[1], 0) + 1
            else:
                present_b[sq[1]] = present_b.get(sq[1], 0) + 1

    cap_by_white = []
    cap_by_black = []
    for pt in ("Q", "R", "B", "N", "p"):
        cap_by_white.extend(["b" + pt] * max(0, STARTING_COUNTS[pt] - present_b[pt]))
        cap_by_black.extend(["w" + pt] * max(0, STARTING_COUNTS[pt] - present_w[pt]))

    w_mat = sum(present_w[pt] * PIECE_MAT_VALUE[pt] for pt in PIECE_MAT_VALUE)
    b_mat = sum(present_b[pt] * PIECE_MAT_VALUE[pt] for pt in PIECE_MAT_VALUE)
    return cap_by_white, cap_by_black, w_mat - b_mat


def draw_player_bar(
    screen,
    rect: p.Rect,
    name: str,
    is_ai: bool,
    is_white: bool,
    is_active: bool,
    captured_pieces: list,
    advantage: int,
    mini_images: dict,
    clock_text: str | None,
    low_time: bool = False,
):
    """Draw a modern Chess.com/Lichess-style player bar with avatar, captured pieces, and clock."""
    p.draw.rect(screen, SURFACE, rect, border_radius=9)
    border_col = ACCENT if is_active else BORDER
    p.draw.rect(screen, border_col, rect, 1, border_radius=9)

    # Avatar badge
    av_rect = p.Rect(rect.x + 8, rect.y + 8, 32, 32)
    av_bg = p.Color("#e2e8f0") if is_white else p.Color("#2b3344")
    av_fg = p.Color("#11141a") if is_white else WHITE
    p.draw.rect(screen, av_bg, av_rect, border_radius=7)
    p.draw.rect(screen, BORDER_BRIGHT, av_rect, 1, border_radius=7)
    ico = get_icon("robot" if is_ai else "user", 18, av_fg)
    screen.blit(ico, ico.get_rect(center=av_rect.center))

    # Player name & side tag
    draw_text(
        screen, name, 13, WHITE if is_active else TEXT_SECONDARY,
        pos=(av_rect.right + 10, rect.y + 6), bold=True,
    )

    # Captured pieces row beneath name (with high-contrast mini sprites!)
    cx = av_rect.right + 10
    cy = rect.y + 24
    for piece in captured_pieces[:14]:
        img = mini_images.get(piece)
        if img is not None:
            screen.blit(img, (cx, cy))
            cx += 15

    if advantage > 0:
        draw_text(screen, f"+{advantage}", 12, GOLD, pos=(cx + 6, cy + 2), bold=True, mono=True)

    # Integrated Clock Pill on right side
    if clock_text is not None:
        clk_rect = p.Rect(rect.right - 108, rect.y + 7, 100, 34)
        if low_time and is_active:
            clk_bg = DANGER
            clk_fg = WHITE
            clk_bd = p.Color("#fca5a5")
        elif is_active:
            clk_bg = p.Color("#f1f5f9") if is_white else ACCENT
            clk_fg = p.Color("#0f1218") if is_white else WHITE
            clk_bd = WHITE if is_white else ACCENT_HOVER
        else:
            clk_bg = CARD
            clk_fg = MUTED
            clk_bd = BORDER

        p.draw.rect(screen, clk_bg, clk_rect, border_radius=7)
        p.draw.rect(screen, clk_bd, clk_rect, 1, border_radius=7)
        draw_text(screen, clock_text, 19, clk_fg, center=clk_rect.center, bold=True, mono=True)


def get_promotion_card_layout(board_x: int, board_y: int, board_size: int):
    """Return (modal_box_rect, list[(piece_code, tile_rect)]) for centered Promotion Card."""
    tile_w = 88
    tile_h = 104
    gap = 12
    pad = 20
    box_w = pad * 2 + tile_w * 4 + gap * 3
    box_h = 176
    box = p.Rect(
        board_x + (board_size - box_w) // 2,
        board_y + (board_size - box_h) // 2,
        box_w,
        box_h,
    )
    tiles = []
    for idx, pt in enumerate(("Q", "R", "B", "N")):
        tx = box.x + pad + idx * (tile_w + gap)
        ty = box.y + 52
        tiles.append((pt, p.Rect(tx, ty, tile_w, tile_h)))
    return box, tiles


def draw_promotion_modal(screen, board_x: int, board_y: int, board_size: int, color: str, images: dict):
    """Draw a polished dark floating promotion card with shadow, title, and Vietnamese piece names."""
    overlay = p.Surface((board_size, board_size), p.SRCALPHA)
    overlay.fill((6, 9, 15, 165))
    screen.blit(overlay, (board_x, board_y))

    box, tiles = get_promotion_card_layout(board_x, board_y, board_size)
    draw_shadow(screen, box, radius=14, offset_y=8, spread=10, alpha=110)
    p.draw.rect(screen, SURFACE, box, border_radius=14)
    p.draw.rect(screen, ACCENT, box, 2, border_radius=14)

    draw_text(screen, "Chọn quân phong cấp", 17, WHITE, center=(box.centerx, box.y + 26), bold=True)

    mouse = p.mouse.get_pos()
    for pt, r in tiles:
        hovered = r.collidepoint(mouse)
        bg = ACCENT if hovered else CARD
        bd = ACCENT_HOVER if hovered else BORDER_BRIGHT
        p.draw.rect(screen, bg, r, border_radius=10)
        p.draw.rect(screen, bd, r, 2 if hovered else 1, border_radius=10)

        # Light circle behind black pieces so black promotion options pop cleanly
        if color == "b":
            p.draw.circle(screen, p.Color("#cbd5e1"), (r.centerx, r.y + 42), 28)

        img = images[color + pt]
        screen.blit(img, img.get_rect(center=(r.centerx, r.y + 42)))
        draw_text(
            screen,
            PROMO_NAMES_VI[pt],
            13,
            WHITE if hovered else TEXT_SECONDARY,
            center=(r.centerx, r.bottom - 16),
            bold=True,
        )
    return tiles


def draw_tooltip(screen, anchor_rect: p.Rect, text: str):
    """Draw a clean floating tooltip centered above anchor_rect."""
    font = get_font(11, bold=True)
    surf = font.render(text, True, WHITE)
    pad_x, pad_y = 9, 5
    w = surf.get_width() + pad_x * 2
    h = surf.get_height() + pad_y * 2
    x = max(8, min(screen.get_width() - w - 8, anchor_rect.centerx - w // 2))
    y = max(8, anchor_rect.y - h - 7)
    box = p.Rect(x, y, w, h)
    p.draw.rect(screen, p.Color("#0b0f17"), box, border_radius=6)
    p.draw.rect(screen, BORDER_BRIGHT, box, 1, border_radius=6)
    screen.blit(surf, surf.get_rect(center=box.center))
