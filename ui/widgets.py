"""Reusable Pygame UI widgets: buttons, eval bar, promotion modal, arrows, captured pieces."""

import math
import pygame as p

from ai.search import CHECKMATE, MATE_THRESHOLD
from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
    BORDER,
    CARD,
    CARD_HOVER,
    DANGER,
    GOLD,
    MUTED,
    WHITE,
    get_font,
)

PIECE_MAT_VALUE = {"p": 1, "N": 3, "B": 3, "R": 5, "Q": 9}
STARTING_COUNTS = {"p": 8, "N": 2, "B": 2, "R": 2, "Q": 1}


def draw_text(screen, text, size, color, center=None, pos=None, right_pos=None, bold=False):
    font = get_font(size, bold=bold)
    img = font.render(str(text), True, color)
    rect = img.get_rect()
    if center is not None:
        rect.center = center
    elif right_pos is not None:
        rect.topright = right_pos
    elif pos is not None:
        rect.topleft = pos
    screen.blit(img, rect)
    return rect


def draw_button(
    screen,
    rect: p.Rect,
    text: str,
    selected: bool = False,
    danger: bool = False,
    disabled: bool = False,
    font_size: int = 15,
):
    mouse = p.mouse.get_pos()
    hovered = (not disabled) and rect.collidepoint(mouse)

    if disabled:
        color = p.Color("#252932")
        txt_color = p.Color("#687082")
    elif danger:
        color = p.Color("#ef6464") if hovered else DANGER
        txt_color = WHITE
    elif selected:
        color = ACCENT_HOVER if hovered else ACCENT
        txt_color = WHITE
    elif hovered:
        color = CARD_HOVER
        txt_color = WHITE
    else:
        color = CARD
        txt_color = WHITE

    p.draw.rect(screen, color, rect, border_radius=8)
    p.draw.rect(screen, BORDER, rect, 1, border_radius=8)
    draw_text(screen, text, font_size, txt_color, center=rect.center, bold=True)
    return rect


def draw_eval_bar(screen, rect: p.Rect, score_cp: int, flipped: bool = False):
    """Draw a vertical evaluation bar (+White / -Black) with numeric/mate label."""
    # Map centipawns to [0.04, 0.96] using smooth sigmoid
    if abs(score_cp) >= MATE_THRESHOLD:
        white_ratio = 0.98 if score_cp > 0 else 0.02
    else:
        clamped = max(-1500, min(1500, score_cp))
        white_ratio = 1.0 / (1.0 + math.exp(-clamped / 320.0))
        white_ratio = max(0.04, min(0.96, white_ratio))

    white_h = int(rect.height * white_ratio)
    black_h = rect.height - white_h

    dark_col = p.Color("#2d313a")
    light_col = p.Color("#ebeef5")

    if not flipped:
        # Black on top, White on bottom
        p.draw.rect(screen, dark_col, p.Rect(rect.x, rect.y, rect.width, black_h))
        p.draw.rect(screen, light_col, p.Rect(rect.x, rect.y + black_h, rect.width, white_h))
    else:
        # White on top, Black on bottom
        p.draw.rect(screen, light_col, p.Rect(rect.x, rect.y, rect.width, white_h))
        p.draw.rect(screen, dark_col, p.Rect(rect.x, rect.y + white_h, rect.width, black_h))

    # Center equality tick
    mid_y = rect.y + rect.height // 2
    p.draw.line(screen, ACCENT, (rect.x, mid_y), (rect.right - 1, mid_y), 1)
    p.draw.rect(screen, BORDER, rect, 1)

    # Label text
    if abs(score_cp) >= MATE_THRESHOLD:
        plies_to_mate = max(1, CHECKMATE - abs(score_cp))
        moves_to_mate = (plies_to_mate + 1) // 2
        label = f"M{moves_to_mate}"
    else:
        val = abs(score_cp) / 100.0
        label = f"{val:.1f}" if val < 10 else f"{int(val)}"

    white_winning = score_cp >= 0
    if (white_winning and not flipped) or ((not white_winning) and flipped):
        # Put label at bottom
        txt_col = p.Color("#1a1d24") if white_winning else WHITE
        draw_text(screen, label, 10, txt_col, center=(rect.centerx, rect.bottom - 10), bold=True)
    else:
        txt_col = p.Color("#1a1d24") if white_winning else WHITE
        draw_text(screen, label, 10, txt_col, center=(rect.centerx, rect.y + 10), bold=True)


def draw_arrow(screen, start_px: tuple[int, int], end_px: tuple[int, int], color=GOLD):
    """Draw a clean semi-transparent tactical/hint arrow between two board pixel centers."""
    x1, y1 = start_px
    x2, y2 = end_px
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 4:
        return

    ux, uy = dx / dist, dy / dist
    head_len = 22
    head_w = 13
    shaft_end = (x2 - ux * head_len, y2 - uy * head_len)

    p.draw.line(screen, color, (x1, y1), shaft_end, 8)
    left = (shaft_end[0] - uy * head_w, shaft_end[1] + ux * head_w)
    right = (shaft_end[0] + uy * head_w, shaft_end[1] - ux * head_w)
    p.draw.polygon(screen, color, [(x2, y2), left, right])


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

    # Pieces captured BY white are missing black pieces
    cap_by_white = []
    cap_by_black = []
    for pt in ("Q", "R", "B", "N", "p"):
        missing_b = max(0, STARTING_COUNTS[pt] - present_b[pt])
        missing_w = max(0, STARTING_COUNTS[pt] - present_w[pt])
        cap_by_white.extend(["b" + pt] * missing_b)
        cap_by_black.extend(["w" + pt] * missing_w)

    w_mat = sum(present_w[pt] * PIECE_MAT_VALUE[pt] for pt in PIECE_MAT_VALUE)
    b_mat = sum(present_b[pt] * PIECE_MAT_VALUE[pt] for pt in PIECE_MAT_VALUE)
    return cap_by_white, cap_by_black, w_mat - b_mat


def draw_captured_strip(screen, rect: p.Rect, label: str, captured_pieces: list, advantage: int, mini_images: dict):
    """Draw a compact player header strip showing captured enemy pieces and material lead."""
    p.draw.rect(screen, p.Color("#1b1e26"), rect)
    draw_text(screen, label, 12, MUTED, pos=(rect.x + 8, rect.y + 6), bold=True)

    x = rect.x + 92
    for piece in captured_pieces[:15]:
        img = mini_images.get(piece)
        if img is not None:
            screen.blit(img, (x, rect.y + 3))
            x += 18

    if advantage > 0:
        draw_text(screen, f"+{advantage}", 12, GOLD, pos=(x + 6, rect.y + 6), bold=True)


def get_promotion_rects(board_x: int, board_y: int, sq_size: int, color: str, end_col: int, flipped: bool):
    """Return list of (piece_code, pygame.Rect) for the 4 promotion choices."""
    vis_col = 7 - end_col if flipped else end_col
    # Anchor at top edge if promoting toward top of screen, else upward from bottom
    at_top = (color == "w" and not flipped) or (color == "b" and flipped)
    rects = []
    for idx, pt in enumerate(("Q", "R", "B", "N")):
        vis_row = idx if at_top else (7 - idx)
        r = p.Rect(board_x + vis_col * sq_size, board_y + vis_row * sq_size, sq_size, sq_size)
        rects.append((pt, r))
    return rects


def draw_promotion_modal(screen, board_x, board_y, sq_size, color, end_col, flipped, images):
    """Draw modal overlay and 4 selectable promotion piece tiles on the board."""
    overlay = p.Surface((sq_size * 8, sq_size * 8), p.SRCALPHA)
    overlay.fill((0, 0, 0, 120))
    screen.blit(overlay, (board_x, board_y))

    mouse = p.mouse.get_pos()
    rects = get_promotion_rects(board_x, board_y, sq_size, color, end_col, flipped)
    for pt, r in rects:
        hovered = r.collidepoint(mouse)
        bg = ACCENT if hovered else p.Color("#f0f3f9")
        p.draw.rect(screen, bg, r, border_radius=6)
        p.draw.rect(screen, p.Color("#222630"), r, 2, border_radius=6)
        screen.blit(images[color + pt], r)
    return rects
