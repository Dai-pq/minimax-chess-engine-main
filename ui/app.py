"""UI v3.0 Pygame Chess Application: Hero Menu, Swatch Setup, Integrated Player Bars, Replay, and Async AI."""

from datetime import datetime
import json
import math
import os
import random
import threading
import time

import pygame as p

from ai.evaluation import evaluate_board
from ai.opening_book import OPENING_BOOK
from ai.search import DIFFICULTIES, SearchEngine, SearchResult
from chess_engine.board import GameState
from chess_engine.constants import COLS_TO_FILES, EMPTY, ROWS_TO_RANKS
from chess_engine.fen_pgn import export_pgn
from ui.icons import get_icon
from ui.sound import SoundManager
from ui.theme import (
    ACCENT,
    ACCENT_DARK,
    ACCENT_HOVER,
    BG,
    BOARD_GAP,
    BOARD_SIZE,
    BOARD_THEMES,
    BOARD_X,
    BOARD_Y,
    BORDER,
    BORDER_BRIGHT,
    BRONZE,
    CARD,
    CARD_ACTIVE,
    CARD_ALT,
    DANGER,
    EVAL_BAR_WIDTH,
    EVAL_X,
    GOLD,
    HINT_COLOR,
    MAX_FPS,
    MUTED,
    OUTER_PAD,
    PANEL,
    PANEL_WIDTH,
    PANEL_X,
    PIECE_DRAW_SIZE,
    PLAYER_BAR_HEIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SILVER,
    SQ_SIZE,
    SUCCESS,
    SURFACE,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WHITE,
)
from ui.widgets import (
    build_mini_piece_surface,
    compute_captured_and_material,
    compute_eval_target_ratio,
    draw_arrow,
    draw_button,
    draw_eval_bar,
    draw_hero_background,
    draw_icon_button,
    draw_keycap,
    draw_player_bar,
    draw_promotion_modal,
    draw_shadow,
    draw_text,
    draw_theme_swatch,
    draw_tooltip,
    get_capture_ring_surface,
    get_legal_dot_surface,
    get_promotion_card_layout,
)

LEADERBOARD_FILE = "leaderboard.json"
ASSETS_IMAGES_DIR = os.path.join("assets", "images")
EXPORTS_DIR = "exports"

TIME_MODES = [
    ("3+2", 180.0, 2.0, "3+2 Blitz"),
    ("5 MIN", 300.0, 0.0, "5 phút"),
    ("10 MIN", 600.0, 0.0, "10 phút"),
    ("UNLIMITED", 0.0, 0.0, "Không giới hạn"),
]

DIFFICULTY_META = [
    (1, "EASY", "Depth 2 • ~1000 Elo"),
    (2, "NORMAL", "Depth 3 • ~1400 Elo"),
    (3, "HARD", "Depth 4 • ~1750 Elo"),
    (4, "MASTER", "Depth 6 • ~2000+ Elo"),
]

DRAW_REASON_VI = {
    "STALEMATE": "Hết nước đi (Stalemate)",
    "THREEFOLD REPETITION": "Lặp lại thế cờ 3 lần",
    "FIFTY-MOVE RULE": "Luật 50 nước không ăn quân",
    "INSUFFICIENT MATERIAL": "Không đủ quân chiếu hết",
}


def load_leaderboard() -> list:
    if not os.path.exists(LEADERBOARD_FILE):
        return []
    try:
        with open(LEADERBOARD_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_leaderboard(data: list):
    try:
        with open(LEADERBOARD_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as ex:
        print("Không thể lưu bảng xếp hạng:", ex)


def add_leaderboard_result(difficulty: str, time_mode: str, elapsed_seconds: float, side: str):
    data = load_leaderboard()
    data.append(
        {
            "difficulty": difficulty,
            "mode": time_mode,
            "time": round(elapsed_seconds, 2),
            "side": "Trắng" if side == "WHITE" else "Đen",
        }
    )
    rank = {"MASTER": 4, "HARD": 3, "NORMAL": 2, "EASY": 1}
    data.sort(
        key=lambda x: (
            -rank.get(x.get("difficulty", ""), 0),
            float(x.get("time", 999999)),
        )
    )
    save_leaderboard(data[:30])


def format_clock(seconds: float) -> str:
    seconds = max(0, int(math.ceil(seconds))) if seconds > 0 else 0
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def format_elapsed(seconds: float) -> str:
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class ChessApp:
    """Top-level Pygame Chess v3.0 application controller."""

    def __init__(self):
        self.screen = None
        self.clock = None
        self.images: dict[str, p.Surface] = {}
        self.drag_images: dict[str, p.Surface] = {}
        self.mini_images: dict[str, p.Surface] = {}
        self.sound: SoundManager | None = None
        self.theme_idx = 0  # Classic Wood default
        self._cursor_hand = False

    def init_pygame(self):
        p.init()
        p.display.set_caption("Minimax Chess AI — Pro Edition v3.0")
        self.screen = p.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = p.time.Clock()
        self.sound = SoundManager()
        self.load_images()

    def load_images(self):
        pieces = [
            "wp", "wR", "wN", "wB", "wQ", "wK",
            "bp", "bR", "bN", "bB", "bQ", "bK",
        ]
        drag_size = int(PIECE_DRAW_SIZE * 1.14)
        for piece in pieces:
            path = os.path.join(ASSETS_IMAGES_DIR, piece + ".png")
            raw = p.image.load(path).convert_alpha()
            self.images[piece] = p.transform.smoothscale(raw, (PIECE_DRAW_SIZE, PIECE_DRAW_SIZE))
            self.drag_images[piece] = p.transform.smoothscale(raw, (drag_size, drag_size))
            self.mini_images[piece] = build_mini_piece_surface(raw, piece, size=19)

    def _set_cursor(self, hand: bool):
        if hand == self._cursor_hand:
            return
        self._cursor_hand = hand
        try:
            p.mouse.set_cursor(p.SYSTEM_CURSOR_HAND if hand else p.SYSTEM_CURSOR_ARROW)
        except p.error:
            pass

    def run(self):
        try:
            self.init_pygame()
        except (FileNotFoundError, p.error) as ex:
            print("LỖI KHỞI TẠO PYGAME / TẢI ẢNH QUÂN CỜ:", ex)
            print(f"Hãy đảm bảo thư mục {ASSETS_IMAGES_DIR} tồn tại.")
            p.quit()
            return

        while True:
            action = self.main_menu()
            if action == "quit":
                break
            if action == "setup":
                settings = self.setup_menu()
                if settings is None:
                    break
                if settings == "back":
                    continue
                while True:
                    result = self.play_game(settings)
                    if result == "quit":
                        p.quit()
                        return
                    if result == "menu":
                        break
                    if result == "restart":
                        continue

        p.quit()

    # ------------------------------------------------------------------
    # Coordinate Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def board_to_screen(row: int, col: int, flipped: bool) -> tuple[int, int]:
        vis_r = 7 - row if flipped else row
        vis_c = 7 - col if flipped else col
        return BOARD_X + vis_c * SQ_SIZE, BOARD_Y + vis_r * SQ_SIZE

    @staticmethod
    def screen_to_board(px: int, py: int, flipped: bool):
        if not (BOARD_X <= px < BOARD_X + BOARD_SIZE and BOARD_Y <= py < BOARD_Y + BOARD_SIZE):
            return None
        vis_c = (px - BOARD_X) // SQ_SIZE
        vis_r = (py - BOARD_Y) // SQ_SIZE
        row = 7 - vis_r if flipped else vis_r
        col = 7 - vis_c if flipped else vis_c
        return row, col

    # ------------------------------------------------------------------
    # Screen 1: Hero Main Menu
    # ------------------------------------------------------------------
    def draw_main_menu_frame(self):
        cx = SCREEN_WIDTH // 2
        draw_hero_background(self.screen)

        # Hero emblem badge
        emblem = p.Rect(cx - 34, 72, 68, 68)
        draw_shadow(self.screen, emblem, radius=18, offset_y=6, spread=8, alpha=80)
        p.draw.rect(self.screen, CARD_ACTIVE, emblem, border_radius=18)
        p.draw.rect(self.screen, ACCENT, emblem, 2, border_radius=18)
        crown = get_icon("crown", 38, GOLD)
        self.screen.blit(crown, crown.get_rect(center=emblem.center))

        # Title + Version pill
        draw_text(self.screen, "MINIMAX CHESS AI", 44, WHITE, center=(cx, 180), bold=True)
        pill = p.Rect(cx - 196, 212, 392, 28)
        p.draw.rect(self.screen, SURFACE, pill, border_radius=14)
        p.draw.rect(self.screen, BORDER, pill, 1, border_radius=14)
        draw_text(
            self.screen,
            "v3.0 PRO  •  NEGAMAX  •  ALPHA-BETA  •  OPENING BOOK",
            11,
            ACCENT_HOVER,
            center=pill.center,
            bold=True,
        )

        # Menu Card Container
        card = p.Rect(cx - 195, 266, 390, 316)
        draw_shadow(self.screen, card, radius=16, offset_y=8, spread=10, alpha=95)
        p.draw.rect(self.screen, SURFACE, card, border_radius=16)
        p.draw.rect(self.screen, BORDER, card, 1, border_radius=16)

        play_rect = p.Rect(cx - 165, 290, 330, 56)
        rank_rect = p.Rect(cx - 165, 360, 330, 54)
        guide_rect = p.Rect(cx - 165, 428, 330, 54)
        quit_rect = p.Rect(cx - 165, 502, 330, 52)

        hovered = False
        hovered |= draw_button(self.screen, play_rect, "Chơi mới", selected=True, font_size=17, icon_name="play")
        hovered |= draw_button(self.screen, rank_rect, "Bảng xếp hạng", font_size=16, icon_name="trophy")
        hovered |= draw_button(self.screen, guide_rect, "Hướng dẫn & Phím tắt", font_size=16, icon_name="book")
        hovered |= draw_button(self.screen, quit_rect, "Thoát ứng dụng", ghost_danger=True, font_size=15, icon_name="exit")

        draw_text(
            self.screen,
            "Chuẩn luật FIDE 100%  •  AI đa luồng 60 FPS  •  Kéo-thả & Xem lại nước đi",
            12,
            MUTED,
            center=(cx, SCREEN_HEIGHT - 38),
        )
        return hovered, (play_rect, rank_rect, guide_rect, quit_rect)

    def main_menu(self) -> str:
        while True:
            hovered, (play_rect, rank_rect, guide_rect, quit_rect) = self.draw_main_menu_frame()
            self._set_cursor(hovered)

            for e in p.event.get():
                if e.type == p.QUIT:
                    return "quit"
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return "quit"
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                    if play_rect.collidepoint(e.pos):
                        return "setup"
                    if rank_rect.collidepoint(e.pos):
                        self.show_leaderboard()
                    if guide_rect.collidepoint(e.pos):
                        self.show_guide()
                    if quit_rect.collidepoint(e.pos):
                        return "quit"

            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Screen 2: Card-Based Setup Menu with Visual Theme Swatches
    # ------------------------------------------------------------------
    def draw_setup_frame(self, game_mode: str, difficulty: int, time_idx: int, side: str):
        draw_hero_background(self.screen)
        cx = SCREEN_WIDTH // 2
        draw_text(self.screen, "THIẾT LẬP TRẬN ĐẤU", 28, WHITE, center=(cx, 44), bold=True)
        draw_text(
            self.screen,
            "Tùy chỉnh chế độ chơi, sức mạnh AI, đồng hồ và chủ đề bàn cờ",
            13,
            MUTED,
            center=(cx, 74),
        )

        card_x = 76
        card_w = SCREEN_WIDTH - 152
        hovered = False

        # Card 1: Mode & Difficulty
        c1 = p.Rect(card_x, 102, card_w, 198)
        p.draw.rect(self.screen, SURFACE, c1, border_radius=14)
        p.draw.rect(self.screen, BORDER, c1, 1, border_radius=14)

        inner_x = card_x + 22
        inner_w = card_w - 44

        draw_text(self.screen, "Chế độ chơi", 13, TEXT_SECONDARY, pos=(inner_x, c1.y + 14), bold=True)
        mode_w = (inner_w - 24) // 3
        m_pvai = p.Rect(inner_x, c1.y + 38, mode_w, 42)
        m_pvp = p.Rect(inner_x + mode_w + 12, c1.y + 38, mode_w, 42)
        m_aiai = p.Rect(inner_x + (mode_w + 12) * 2, c1.y + 38, mode_w, 42)
        hovered |= draw_button(self.screen, m_pvai, "Người vs AI", game_mode == "PVAI", font_size=14, icon_name="robot")
        hovered |= draw_button(self.screen, m_pvp, "Người vs Người", game_mode == "PVP", font_size=14, icon_name="user")
        hovered |= draw_button(self.screen, m_aiai, "AI vs AI (Demo)", game_mode == "AIVAI", font_size=14, icon_name="play")

        draw_text(self.screen, "Độ khó AI", 13, TEXT_SECONDARY, pos=(inner_x, c1.y + 98), bold=True)
        diff_w = (inner_w - 36) // 4
        d_rects = []
        for idx, (lvl, name, sub) in enumerate(DIFFICULTY_META):
            r = p.Rect(inner_x + idx * (diff_w + 12), c1.y + 122, diff_w, 56)
            d_rects.append((lvl, r))
            hovered |= draw_button(
                self.screen,
                r,
                name,
                selected=(difficulty == lvl and game_mode != "PVP"),
                disabled=(game_mode == "PVP"),
                font_size=14,
                subtitle=sub,
            )

        # Card 2: Time Control & Side
        c2 = p.Rect(card_x, 316, card_w, 174)
        p.draw.rect(self.screen, SURFACE, c2, border_radius=14)
        p.draw.rect(self.screen, BORDER, c2, 1, border_radius=14)

        draw_text(self.screen, "Kiểm soát thời gian", 13, TEXT_SECONDARY, pos=(inner_x, c2.y + 14), bold=True)
        t_rects = []
        for idx, (_, _, _, lbl) in enumerate(TIME_MODES):
            r = p.Rect(inner_x + idx * (diff_w + 12), c2.y + 38, diff_w, 42)
            t_rects.append((idx, r))
            hovered |= draw_button(self.screen, r, lbl, selected=(time_idx == idx), font_size=13)

        draw_text(self.screen, "Chọn phe (chế độ Người vs AI)", 13, TEXT_SECONDARY, pos=(inner_x, c2.y + 96), bold=True)
        side_w = (inner_w - 24) // 3
        s_white = p.Rect(inner_x, c2.y + 120, side_w, 40)
        s_black = p.Rect(inner_x + side_w + 12, c2.y + 120, side_w, 40)
        s_rand = p.Rect(inner_x + (side_w + 12) * 2, c2.y + 120, side_w, 40)
        hovered |= draw_button(self.screen, s_white, "Quân Trắng (đi trước)", side == "WHITE" and game_mode == "PVAI", disabled=(game_mode != "PVAI"), font_size=13)
        hovered |= draw_button(self.screen, s_black, "Quân Đen (đi sau)", side == "BLACK" and game_mode == "PVAI", disabled=(game_mode != "PVAI"), font_size=13)
        hovered |= draw_button(self.screen, s_rand, "Ngẫu nhiên", side == "RANDOM" and game_mode == "PVAI", disabled=(game_mode != "PVAI"), font_size=13)

        # Card 3: Board Theme Swatches (5 visual previews)
        c3 = p.Rect(card_x, 506, card_w, 102)
        p.draw.rect(self.screen, SURFACE, c3, border_radius=14)
        p.draw.rect(self.screen, BORDER, c3, 1, border_radius=14)
        draw_text(self.screen, "Chủ đề bàn cờ", 13, TEXT_SECONDARY, pos=(inner_x, c3.y + 14), bold=True)

        sw_gap = 10
        sw_w = (inner_w - sw_gap * (len(BOARD_THEMES) - 1)) // len(BOARD_THEMES)
        theme_rects = []
        for idx, (t_name, light_c, dark_c, _) in enumerate(BOARD_THEMES):
            r = p.Rect(inner_x + idx * (sw_w + sw_gap), c3.y + 40, sw_w, 46)
            theme_rects.append((idx, r))
            hovered |= draw_theme_swatch(self.screen, r, t_name, light_c, dark_c, selected=(self.theme_idx == idx))

        # Footer action bar
        back_rect = p.Rect(card_x, 632, 200, 50)
        start_rect = p.Rect(card_x + card_w - 240, 632, 240, 50)
        hovered |= draw_button(self.screen, back_rect, "Quay lại", ghost=True, font_size=15)
        hovered |= draw_button(self.screen, start_rect, "Bắt đầu trận đấu", selected=True, font_size=16, icon_name="play")

        return hovered, {
            "m_pvai": m_pvai, "m_pvp": m_pvp, "m_aiai": m_aiai,
            "d_rects": d_rects, "t_rects": t_rects,
            "s_white": s_white, "s_black": s_black, "s_rand": s_rand,
            "theme_rects": theme_rects,
            "back": back_rect, "start": start_rect,
        }

    def setup_menu(self):
        game_mode = "PVAI"
        difficulty = 2
        time_idx = 1
        side = "WHITE"

        while True:
            hovered, r = self.draw_setup_frame(game_mode, difficulty, time_idx, side)
            self._set_cursor(hovered)

            for e in p.event.get():
                if e.type == p.QUIT:
                    return None
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return "back"
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                    pos = e.pos
                    if r["m_pvai"].collidepoint(pos):
                        game_mode = "PVAI"
                    elif r["m_pvp"].collidepoint(pos):
                        game_mode = "PVP"
                    elif r["m_aiai"].collidepoint(pos):
                        game_mode = "AIVAI"
                    elif r["back"].collidepoint(pos):
                        return "back"
                    elif r["start"].collidepoint(pos):
                        actual_side = random.choice(["WHITE", "BLACK"]) if side == "RANDOM" else side
                        t_key, t_base, t_inc, _ = TIME_MODES[time_idx]
                        return {
                            "game_mode": game_mode,
                            "difficulty": difficulty,
                            "time_mode": t_key,
                            "base_seconds": t_base,
                            "increment": t_inc,
                            "side": actual_side,
                        }
                    else:
                        if game_mode != "PVP":
                            for lvl, rect in r["d_rects"]:
                                if rect.collidepoint(pos):
                                    difficulty = lvl
                        for idx, rect in r["t_rects"]:
                            if rect.collidepoint(pos):
                                time_idx = idx
                        if game_mode == "PVAI":
                            if r["s_white"].collidepoint(pos):
                                side = "WHITE"
                            elif r["s_black"].collidepoint(pos):
                                side = "BLACK"
                            elif r["s_rand"].collidepoint(pos):
                                side = "RANDOM"
                        for idx, rect in r["theme_rects"]:
                            if rect.collidepoint(pos):
                                self.theme_idx = idx

            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Screen 3: Podium Leaderboard
    # ------------------------------------------------------------------
    def draw_leaderboard_frame(self, diff_filter: str, confirm_clear: bool, entries: list | None = None):
        draw_hero_background(self.screen)
        cx = SCREEN_WIDTH // 2
        draw_text(self.screen, "BẢNG XẾP HẠNG CHIẾN THẮNG", 28, WHITE, center=(cx, 46), bold=True)
        draw_text(
            self.screen,
            "Ghi nhận các ván người chơi đánh bại AI — xếp ưu tiên độ khó & tốc độ",
            13,
            MUTED,
            center=(cx, 76),
        )

        # Filter pills
        filters = [("ALL", "Tất cả"), ("MASTER", "MASTER"), ("HARD", "HARD"), ("NORMAL", "NORMAL"), ("EASY", "EASY")]
        f_rects = []
        hovered = False
        fx = cx - 265
        for f_key, f_lbl in filters:
            r = p.Rect(fx, 102, 100, 32)
            f_rects.append((f_key, r))
            hovered |= draw_button(self.screen, r, f_lbl, selected=(diff_filter == f_key), font_size=12, radius=16)
            fx += 108

        # Table container card
        card = p.Rect(90, 150, SCREEN_WIDTH - 180, 464)
        draw_shadow(self.screen, card, radius=14, offset_y=6, spread=8, alpha=80)
        p.draw.rect(self.screen, SURFACE, card, border_radius=14)
        p.draw.rect(self.screen, BORDER, card, 1, border_radius=14)

        headers = ["HẠNG", "ĐỘ KHÓ AI", "CHẾ ĐỘ THỜI GIAN", "PHE CHƠI", "HOÀN THÀNH"]
        xs = [card.x + 36, card.x + 150, card.x + 335, card.x + 545, card.x + 690]
        header_bar = p.Rect(card.x + 1, card.y + 1, card.width - 2, 42)
        p.draw.rect(self.screen, CARD, header_bar, border_top_left_radius=13, border_top_right_radius=13)
        for x, h in zip(xs, headers):
            draw_text(self.screen, h, 12, TEXT_SECONDARY, pos=(x, card.y + 14), bold=True)

        data = entries if entries is not None else load_leaderboard()
        if diff_filter != "ALL":
            data = [d for d in data if d.get("difficulty") == diff_filter]
        data = data[:10]

        if not data:
            ico = get_icon("trophy", 46, MUTED)
            self.screen.blit(ico, ico.get_rect(center=(cx, card.centery - 16)))
            draw_text(self.screen, "Chưa có thành tích nào ở mục này.", 16, TEXT_SECONDARY, center=(cx, card.centery + 32), bold=True)
            draw_text(self.screen, "Hãy đánh bại AI để ghi tên vào bảng xếp hạng!", 13, MUTED, center=(cx, card.centery + 58))
        else:
            y = card.y + 48
            medal_colors = {1: GOLD, 2: SILVER, 3: BRONZE}
            for i, item in enumerate(data, 1):
                row_rect = p.Rect(card.x + 10, y, card.width - 20, 38)
                row_bg = CARD_ALT if i % 2 == 0 else SURFACE
                p.draw.rect(self.screen, row_bg, row_rect, border_radius=7)

                if i in medal_colors:
                    ico = get_icon("trophy", 18, medal_colors[i])
                    self.screen.blit(ico, (xs[0], y + 10))
                    draw_text(self.screen, f"#{i}", 13, medal_colors[i], pos=(xs[0] + 24, y + 10), bold=True, mono=True)
                else:
                    draw_text(self.screen, f"#{i}", 13, MUTED, pos=(xs[0] + 10, y + 10), bold=True, mono=True)

                diff = item.get("difficulty", "")
                diff_col = GOLD if diff == "MASTER" else (ACCENT_HOVER if diff == "HARD" else TEXT_PRIMARY)
                draw_text(self.screen, diff, 13, diff_col, pos=(xs[1], y + 10), bold=True)
                draw_text(self.screen, item.get("mode", ""), 13, TEXT_SECONDARY, pos=(xs[2], y + 10))
                side_raw = item.get("side", "")
                side_vi = "Trắng" if side_raw == "WHITE" else ("Đen" if side_raw == "BLACK" else side_raw)
                draw_text(self.screen, side_vi, 13, TEXT_SECONDARY, pos=(xs[3], y + 10))
                draw_text(self.screen, format_elapsed(float(item.get("time", 0))), 14, WHITE, pos=(xs[4], y + 9), bold=True, mono=True)
                y += 41

        back_rect = p.Rect(card.x, 636, 200, 48)
        clear_rect = p.Rect(card.right - 220, 636, 220, 48)
        hovered |= draw_button(self.screen, back_rect, "Quay lại", ghost=True, font_size=15)
        clear_lbl = "Bấm lại để xác nhận xóa" if confirm_clear else "Xóa bảng xếp hạng"
        hovered |= draw_button(
            self.screen,
            clear_rect,
            clear_lbl,
            danger=confirm_clear,
            ghost_danger=not confirm_clear,
            disabled=(len(load_leaderboard()) == 0),
            font_size=13,
        )
        return hovered, f_rects, back_rect, clear_rect

    def show_leaderboard(self):
        diff_filter = "ALL"
        confirm_clear = False
        while True:
            hovered, f_rects, back_rect, clear_rect = self.draw_leaderboard_frame(diff_filter, confirm_clear)
            self._set_cursor(hovered)

            for e in p.event.get():
                if e.type == p.QUIT:
                    return
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                    pos = e.pos
                    if back_rect.collidepoint(pos):
                        return
                    if clear_rect.collidepoint(pos) and load_leaderboard():
                        if confirm_clear:
                            save_leaderboard([])
                            confirm_clear = False
                        else:
                            confirm_clear = True
                    else:
                        confirm_clear = False
                        for f_key, rect in f_rects:
                            if rect.collidepoint(pos):
                                diff_filter = f_key

            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Screen 4: 2-Column Guide & 3D Keycap Shortcuts
    # ------------------------------------------------------------------
    def draw_guide_frame(self):
        draw_hero_background(self.screen)
        cx = SCREEN_WIDTH // 2
        draw_text(self.screen, "HƯỚNG DẪN & PHÍM TẮT", 28, WHITE, center=(cx, 46), bold=True)
        draw_text(
            self.screen,
            "Thao tác trực quan, đầy đủ luật FIDE và công cụ phân tích ván cờ",
            13,
            MUTED,
            center=(cx, 76),
        )

        # Left Card: Gameplay & FIDE Rules
        left_card = p.Rect(66, 108, 430, 502)
        p.draw.rect(self.screen, SURFACE, left_card, border_radius=14)
        p.draw.rect(self.screen, BORDER, left_card, 1, border_radius=14)
        draw_text(self.screen, "Cách chơi & Luật cờ FIDE", 17, ACCENT_HOVER, pos=(left_card.x + 24, left_card.y + 20), bold=True)

        guide_items = [
            ("Di chuyển linh hoạt", "Click quân rồi click ô đích, hoặc kéo-thả trực tiếp."),
            ("Phong cấp đủ 4 quân", "Khi tốt đến hàng cuối, chọn Hậu / Xe / Tượng / Mã."),
            ("Luật đặc biệt chuẩn FIDE", "Nhập thành gần/xa, bắt tốt qua đường đúng luật ghim."),
            ("Tự động nhận diện hòa cờ", "Hết nước đi, lặp thế cờ 3 lần, luật 50 nước, thiếu quân."),
            ("AI đa luồng mượt 60 FPS", "Không đơ cửa sổ khi AI suy nghĩ ở HARD / MASTER."),
            ("Thanh đánh giá & Khai cuộc", "Eval Bar trực tiếp + tự nhận tên khai cuộc kinh điển."),
            ("Xem lại từng nước đi", "Nhấp vào lịch sử hoặc dùng nút < > để tua bàn cờ."),
        ]
        y = left_card.y + 62
        for title, desc in guide_items:
            p.draw.circle(self.screen, ACCENT, (left_card.x + 30, y + 8), 4)
            draw_text(self.screen, title, 14, WHITE, pos=(left_card.x + 44, y - 2), bold=True)
            draw_text(self.screen, desc, 12, TEXT_SECONDARY, pos=(left_card.x + 44, y + 19))
            y += 61

        # Right Card: 3D Keyboard Shortcuts
        right_card = p.Rect(516, 108, 420, 502)
        p.draw.rect(self.screen, SURFACE, right_card, border_radius=14)
        p.draw.rect(self.screen, BORDER, right_card, 1, border_radius=14)
        draw_text(self.screen, "Bảng phím tắt nhanh", 17, GOLD, pos=(right_card.x + 24, right_card.y + 20), bold=True)

        shortcuts = [
            ("Z", "Hoàn tác nước đi (Undo)"),
            ("H", "Gợi ý nước đi tốt nhất (Hint Arrow)"),
            ("F", "Xoay góc nhìn bàn cờ Trắng / Đen"),
            ("← / →", "Tua lùi / tiến xem lại lịch sử nước đi"),
            ("P", "Xuất biên bản ván cờ ra file .pgn"),
            ("T", "Chuyển nhanh giữa 5 chủ đề bàn cờ"),
            ("M", "Bật / tắt hiệu ứng âm thanh"),
            ("R", "Bắt đầu lại ván đấu mới"),
            ("ESC", "Hủy chọn phong cấp / Quay về Menu"),
        ]
        y = right_card.y + 62
        for key_lbl, desc in shortcuts:
            row_r = p.Rect(right_card.x + 20, y - 4, right_card.width - 40, 40)
            p.draw.rect(self.screen, CARD_ALT, row_r, border_radius=8)
            draw_keycap(self.screen, (row_r.x + 10, row_r.y + 7), key_lbl)
            draw_text(self.screen, desc, 13, TEXT_PRIMARY, midleft=(row_r.x + 92, row_r.centery))
            y += 48

        back_rect = p.Rect(cx - 110, 636, 220, 48)
        hovered = draw_button(self.screen, back_rect, "Quay lại", selected=True, font_size=15)
        return hovered, back_rect

    def show_guide(self):
        while True:
            hovered, back_rect = self.draw_guide_frame()
            self._set_cursor(hovered)

            for e in p.event.get():
                if e.type == p.QUIT:
                    return
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1 and back_rect.collidepoint(e.pos):
                    return

            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Screen 5: Pro Gameplay Loop (Non-Blocking AI + Interactive Replay)
    # ------------------------------------------------------------------
    def play_game(self, settings: dict) -> str:
        game_mode = settings["game_mode"]
        engine = SearchEngine(difficulty=settings["difficulty"])
        hint_engine = SearchEngine(difficulty=max(2, settings["difficulty"]))

        gs = GameState()
        valid_moves = gs.get_valid_moves()

        human_white = (game_mode == "PVP") or (game_mode == "PVAI" and settings["side"] == "WHITE")
        human_black = (game_mode == "PVP") or (game_mode == "PVAI" and settings["side"] == "BLACK")
        flipped = game_mode == "PVAI" and settings["side"] == "BLACK"

        timed = settings["base_seconds"] > 0
        white_time = float(settings["base_seconds"])
        black_time = float(settings["base_seconds"])
        increment = float(settings["increment"])

        game_over = False
        show_result_modal = False
        result_title = ""
        result_subtitle = ""
        winner_side = ""  # "WHITE", "BLACK", "DRAW"
        pgn_result = "*"
        result_saved = False

        # Snapshots for interactive move replay: index ply -> (board_copy, last_move, in_check, king_pos)
        def make_snapshot(state: GameState):
            last_mv = state.move_log[-1] if state.move_log else None
            king_pos = state.white_king_pos if state.white_to_move else state.black_king_pos
            return ([row[:] for row in state.board], last_mv, state.in_check, king_pos)

        snapshots = [make_snapshot(gs)]
        view_ply = 0  # 0..len(gs.move_log); live when view_ply == len(gs.move_log)
        opening_name = ""

        # Interaction states
        sq_selected = None
        dragging = False
        drag_piece = None
        drag_origin = None
        drag_pos = (0, 0)
        pending_promotion = None  # (start_sq, end_sq, color)

        # AI background worker state
        ai_thread = None
        ai_stop_event = None
        ai_result_box = {}
        search_gen = 0

        # Hint worker state
        hint_move = None
        hint_thread = None
        hint_stop_event = None
        hint_box = {}
        hint_gen = 0

        # Telemetry & smooth animation states
        eval_cp = 0
        eval_display_ratio = 0.5
        ai_thinking_sec = 0.0
        ai_nodes = 0
        ai_depth = 0
        ai_last_move = "-"
        ai_from_book = False
        ai_start_ts = 0.0
        move_scroll = 0
        toast_msg = ""
        toast_until = 0.0

        last_tick = time.perf_counter()
        game_start = last_tick
        final_duration = 0.0

        # Layout rects in right panel
        px = PANEL_X + 16
        pw = PANEL_WIDTH - 32

        # Replay nav buttons below Move Log
        nav_y = 542
        nav_w = (pw - 18) // 4
        nav_first = p.Rect(px, nav_y, nav_w, 30)
        nav_prev = p.Rect(px + nav_w + 6, nav_y, nav_w, 30)
        nav_next = p.Rect(px + (nav_w + 6) * 2, nav_y, nav_w, 30)
        nav_last = p.Rect(px + (nav_w + 6) * 3, nav_y, nav_w, 30)

        # Toolbar Row 1 & Row 2
        tb_w = (pw - 16) // 3
        tb_y1 = SCREEN_HEIGHT - 102
        tb_y2 = SCREEN_HEIGHT - 54
        undo_rect = p.Rect(px, tb_y1, tb_w, 40)
        hint_rect = p.Rect(px + tb_w + 8, tb_y1, tb_w, 40)
        flip_rect = p.Rect(px + (tb_w + 8) * 2, tb_y1, tb_w, 40)

        pgn_rect = p.Rect(px, tb_y2, tb_w, 40)
        restart_rect = p.Rect(px + tb_w + 8, tb_y2, tb_w, 40)
        menu_rect = p.Rect(px + (tb_w + 8) * 2, tb_y2, tb_w, 40)

        # Header compact icon toggles (top-right of panel)
        sound_rect = p.Rect(PANEL_X + PANEL_WIDTH - 48, 14, 32, 30)
        theme_btn_rect = p.Rect(PANEL_X + PANEL_WIDTH - 86, 14, 32, 30)

        # Modal & banner buttons
        cx_b = BOARD_X + BOARD_SIZE // 2
        cy_b = BOARD_Y + BOARD_SIZE // 2
        modal_again = p.Rect(cx_b - 168, cy_b + 66, 114, 42)
        modal_review = p.Rect(cx_b - 46, cy_b + 66, 118, 42)
        modal_menu = p.Rect(cx_b + 80, cy_b + 66, 88, 42)

        banner_again = p.Rect(BOARD_X + BOARD_SIZE - 190, BOARD_Y + 10, 90, 28)
        banner_menu = p.Rect(BOARD_X + BOARD_SIZE - 94, BOARD_Y + 10, 84, 28)

        def cancel_workers():
            nonlocal ai_thread, ai_stop_event, search_gen
            nonlocal hint_thread, hint_stop_event, hint_gen, hint_move
            search_gen += 1
            if ai_stop_event is not None:
                ai_stop_event.set()
            ai_thread = None
            ai_stop_event = None
            ai_result_box.clear()

            hint_gen += 1
            if hint_stop_event is not None:
                hint_stop_event.set()
            hint_thread = None
            hint_stop_event = None
            hint_box.clear()
            hint_move = None

        def is_human_turn() -> bool:
            return (gs.white_to_move and human_white) or ((not gs.white_to_move) and human_black)

        def is_live_view() -> bool:
            return view_ply == len(gs.move_log)

        def set_endgame(win_side: str, title: str, subtitle: str, pgn_res: str):
            nonlocal game_over, show_result_modal, winner_side, result_title, result_subtitle, pgn_result, final_duration
            game_over = True
            show_result_modal = True
            winner_side = win_side
            result_title = title
            result_subtitle = subtitle
            pgn_result = pgn_res
            final_duration = time.perf_counter() - game_start
            cancel_workers()
            self.sound.play("game_over")

        def check_game_end():
            if gs.checkmate:
                if gs.white_to_move:
                    win_title = "Bạn thua!" if (game_mode == "PVAI" and settings["side"] == "WHITE") else ("Bạn thắng!" if game_mode == "PVAI" else "Đen thắng!")
                    set_endgame("BLACK", win_title, "Chiếu hết • Quân Đen chiến thắng", "0-1")
                else:
                    win_title = "Bạn thắng!" if (game_mode == "PVAI" and settings["side"] == "WHITE") else ("Bạn thua!" if game_mode == "PVAI" else "Trắng thắng!")
                    set_endgame("WHITE", win_title, "Chiếu hết • Quân Trắng chiến thắng", "1-0")
            elif gs.is_draw():
                reason_vi = DRAW_REASON_VI.get(gs.draw_reason, gs.draw_reason)
                set_endgame("DRAW", "Hòa cờ!", f"Hòa • {reason_vi}", "1/2-1/2")

        def apply_move(move, animate=True):
            nonlocal valid_moves, sq_selected, dragging, drag_piece, drag_origin
            nonlocal pending_promotion, hint_move, eval_cp, last_tick
            nonlocal white_time, black_time, move_scroll, view_ply, opening_name

            mover_was_white = gs.white_to_move
            next_moves = gs.make_move(move, record_san=True, valid_moves=valid_moves)

            if timed and increment > 0:
                if mover_was_white:
                    white_time += increment
                else:
                    black_time += increment

            if animate and is_live_view():
                self.animate_move(move, gs.board, flipped)
                last_tick = time.perf_counter()

            valid_moves = next_moves
            snapshots.append(make_snapshot(gs))
            view_ply = len(gs.move_log)

            # Recognize opening name while in opening phase
            detected = OPENING_BOOK.get_opening_name(gs)
            if detected:
                opening_name = detected

            sq_selected = None
            dragging = False
            drag_piece = None
            drag_origin = None
            pending_promotion = None
            hint_move = None
            move_scroll = 0

            if gs.in_check:
                self.sound.play("check")
            elif move.is_pawn_promotion:
                self.sound.play("promote")
            elif move.is_castle:
                self.sound.play("castle")
            elif move.is_capture:
                self.sound.play("capture")
            else:
                self.sound.play("move")

            eval_cp = evaluate_board(gs)
            check_game_end()

        def try_human_move(start_sq, end_sq):
            nonlocal pending_promotion, sq_selected
            matching = [
                m
                for m in valid_moves
                if (m.start_row, m.start_col) == start_sq and (m.end_row, m.end_col) == end_sq
            ]
            if not matching:
                return False
            if len(matching) > 1 and matching[0].is_pawn_promotion:
                pending_promotion = (start_sq, end_sq, matching[0].piece_moved[0])
                sq_selected = None
                return True
            apply_move(matching[0], animate=True)
            return True

        def perform_undo():
            nonlocal valid_moves, game_over, show_result_modal, winner_side, result_title, result_subtitle, pgn_result, result_saved
            nonlocal sq_selected, pending_promotion, eval_cp, last_tick, view_ply, opening_name
            if not gs.move_log:
                return
            cancel_workers()

            if game_mode == "PVAI":
                gs.undo_move()
                if len(snapshots) > 1:
                    snapshots.pop()
                if gs.move_log and not is_human_turn():
                    gs.undo_move()
                    if len(snapshots) > 1:
                        snapshots.pop()
            else:
                gs.undo_move()
                if len(snapshots) > 1:
                    snapshots.pop()

            valid_moves = gs.get_valid_moves()
            view_ply = len(gs.move_log)
            if not gs.move_log:
                opening_name = ""
            game_over = False
            show_result_modal = False
            winner_side = ""
            result_title = ""
            result_subtitle = ""
            pgn_result = "*"
            result_saved = False
            sq_selected = None
            pending_promotion = None
            eval_cp = evaluate_board(gs)
            last_tick = time.perf_counter()

        def trigger_hint():
            nonlocal hint_thread, hint_stop_event, hint_gen, toast_msg, toast_until, view_ply
            if game_over or not valid_moves or hint_thread is not None:
                return
            view_ply = len(gs.move_log)
            hint_gen += 1
            my_gen = hint_gen
            hint_stop_event = threading.Event()
            hint_box.clear()
            gs_copy = gs.clone()
            moves_copy = valid_moves[:]

            def _run_hint(gen_id, stop_ev):
                res = hint_engine.find_best_move(
                    gs_copy, moves_copy, max_depth=4, time_limit=1.2, stop_event=stop_ev
                )
                hint_box["gen"] = gen_id
                hint_box["result"] = res

            hint_thread = threading.Thread(
                target=_run_hint, args=(my_gen, hint_stop_event), daemon=True
            )
            hint_thread.start()
            toast_msg = "Đang phân tích nước đi gợi ý..."
            toast_until = time.perf_counter() + 2.0

        def do_export_pgn():
            nonlocal toast_msg, toast_until
            try:
                os.makedirs(EXPORTS_DIR, exist_ok=True)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filepath = os.path.join(EXPORTS_DIR, f"game_{stamp}.pgn")
                w_name = "Player" if human_white else f"AI ({engine.get_difficulty_name()})"
                b_name = "Player" if human_black else f"AI ({engine.get_difficulty_name()})"
                pgn_str = export_pgn(gs, white_name=w_name, black_name=b_name, result=pgn_result)
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(pgn_str)
                toast_msg = f"Đã xuất PGN: {filepath}"
            except OSError as ex:
                toast_msg = f"Lỗi lưu PGN: {ex}"
            toast_until = time.perf_counter() + 3.2

        def step_view(new_ply: int):
            nonlocal view_ply, sq_selected, dragging, drag_piece, drag_origin
            view_ply = max(0, min(len(gs.move_log), new_ply))
            sq_selected = None
            dragging = False
            drag_piece = None
            drag_origin = None

        # Cached clickable move rects for move-log click-to-jump
        move_click_rects: list[tuple[int, p.Rect]] = []

        # --------------------------------------------------------------
        # Main Game Loop
        # --------------------------------------------------------------
        while True:
            now = time.perf_counter()
            delta = now - last_tick
            last_tick = now

            # Smooth Eval Bar interpolation
            target_ratio = compute_eval_target_ratio(eval_cp)
            eval_display_ratio += (target_ratio - eval_display_ratio) * min(1.0, delta * 9.0)

            # Live game clocks
            if timed and not game_over:
                if gs.white_to_move:
                    white_time -= delta
                    if white_time <= 0:
                        white_time = 0.0
                        t_win = "Bạn thua!" if (game_mode == "PVAI" and settings["side"] == "WHITE") else ("Bạn thắng!" if game_mode == "PVAI" else "Đen thắng!")
                        set_endgame("BLACK", t_win, "Hết giờ • Quân Trắng hết thời gian", "0-1")
                else:
                    black_time -= delta
                    if black_time <= 0:
                        black_time = 0.0
                        t_win = "Bạn thắng!" if (game_mode == "PVAI" and settings["side"] == "WHITE") else ("Bạn thua!" if game_mode == "PVAI" else "Trắng thắng!")
                        set_endgame("WHITE", t_win, "Hết giờ • Quân Đen hết thời gian", "1-0")

            # Harvest finished Hint thread
            if hint_thread is not None and not hint_thread.is_alive():
                if hint_box.get("gen") == hint_gen:
                    res: SearchResult = hint_box.get("result")
                    if res and res.move is not None:
                        hint_move = res.move
                        toast_msg = f"Gợi ý tốt nhất: {res.move.uci()} ({res.score_cp / 100.0:+.2f})"
                        toast_until = time.perf_counter() + 3.0
                hint_thread = None

            # Harvest finished AI thread
            if ai_thread is not None and not ai_thread.is_alive():
                if ai_result_box.get("gen") == search_gen and not game_over:
                    res: SearchResult = ai_result_box.get("result")
                    ai_thread = None
                    ai_stop_event = None
                    if res and res.move is not None:
                        chosen = next(
                            (m for m in valid_moves if m.move_id == res.move.move_id),
                            valid_moves[0] if valid_moves else None,
                        )
                        if chosen is not None:
                            ai_thinking_sec = res.elapsed
                            ai_nodes = res.nodes
                            ai_depth = res.depth
                            ai_from_book = res.from_book
                            ai_last_move = chosen.uci()
                            apply_move(chosen, animate=True)
                            eval_cp = res.score_cp
                else:
                    ai_thread = None
                    ai_stop_event = None

            # Start background AI search if needed
            if not game_over and not is_human_turn() and ai_thread is None and valid_moves:
                search_gen += 1
                my_gen = search_gen
                ai_stop_event = threading.Event()
                ai_result_box.clear()
                ai_start_ts = time.perf_counter()

                remaining = white_time if gs.white_to_move else black_time
                t_limit = DIFFICULTIES[settings["difficulty"]]["time_limit"]
                if timed:
                    t_limit = min(t_limit, max(0.25, remaining * 0.12))

                gs_snapshot = gs.clone()
                moves_snapshot = valid_moves[:]

                def _run_ai(gen_id, stop_ev, limit):
                    res = engine.find_best_move(
                        gs_snapshot, moves_snapshot, time_limit=limit, stop_event=stop_ev
                    )
                    ai_result_box["gen"] = gen_id
                    ai_result_box["result"] = res

                ai_thread = threading.Thread(
                    target=_run_ai, args=(my_gen, ai_stop_event, t_limit), daemon=True
                )
                ai_thread.start()

            # ----------------------------------------------------------
            # Input Handling (Single Clean Event Pipeline)
            # ----------------------------------------------------------
            for e in p.event.get():
                if e.type == p.QUIT:
                    cancel_workers()
                    return "quit"

                if e.type == p.MOUSEWHEEL:
                    total_rows = (len(gs.move_log) + 1) // 2
                    max_scroll = max(0, total_rows - 9)
                    move_scroll = max(0, min(max_scroll, move_scroll + e.y))

                if e.type == p.KEYDOWN:
                    if e.key == p.K_ESCAPE:
                        if pending_promotion is not None:
                            pending_promotion = None
                        elif show_result_modal:
                            show_result_modal = False
                        else:
                            cancel_workers()
                            return "menu"
                    elif e.key == p.K_z:
                        perform_undo()
                    elif e.key == p.K_r:
                        cancel_workers()
                        return "restart"
                    elif e.key == p.K_f:
                        flipped = not flipped
                    elif e.key == p.K_h and is_human_turn() and not game_over:
                        trigger_hint()
                    elif e.key == p.K_p:
                        do_export_pgn()
                    elif e.key == p.K_m:
                        on = self.sound.toggle()
                        toast_msg = "Âm thanh: BẬT" if on else "Âm thanh: TẮT"
                        toast_until = time.perf_counter() + 1.8
                    elif e.key == p.K_t:
                        self.theme_idx = (self.theme_idx + 1) % len(BOARD_THEMES)
                        toast_msg = f"Chủ đề bàn cờ: {BOARD_THEMES[self.theme_idx][0]}"
                        toast_until = time.perf_counter() + 1.8
                    elif e.key == p.K_LEFT:
                        step_view(view_ply - 1)
                    elif e.key == p.K_RIGHT:
                        step_view(view_ply + 1)
                    elif e.key == p.K_HOME:
                        step_view(0)
                    elif e.key == p.K_END:
                        step_view(len(gs.move_log))

                elif e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                    pos = e.pos

                    # Header toggles
                    if sound_rect.collidepoint(pos):
                        self.sound.toggle()
                        continue
                    if theme_btn_rect.collidepoint(pos):
                        self.theme_idx = (self.theme_idx + 1) % len(BOARD_THEMES)
                        toast_msg = f"Chủ đề: {BOARD_THEMES[self.theme_idx][0]}"
                        toast_until = time.perf_counter() + 1.6
                        continue

                    # Replay nav buttons
                    if nav_first.collidepoint(pos):
                        step_view(0)
                        continue
                    if nav_prev.collidepoint(pos):
                        step_view(view_ply - 1)
                        continue
                    if nav_next.collidepoint(pos):
                        step_view(view_ply + 1)
                        continue
                    if nav_last.collidepoint(pos):
                        step_view(len(gs.move_log))
                        continue

                    # Click directly on a move in Move Log
                    jumped = False
                    for ply_target, m_rect in move_click_rects:
                        if m_rect.collidepoint(pos):
                            step_view(ply_target)
                            jumped = True
                            break
                    if jumped:
                        continue

                    # Panel toolbar actions
                    if menu_rect.collidepoint(pos):
                        cancel_workers()
                        return "menu"
                    if restart_rect.collidepoint(pos):
                        cancel_workers()
                        return "restart"
                    if undo_rect.collidepoint(pos):
                        perform_undo()
                        continue
                    if flip_rect.collidepoint(pos):
                        flipped = not flipped
                        continue
                    if hint_rect.collidepoint(pos) and is_human_turn() and not game_over:
                        trigger_hint()
                        continue
                    if pgn_rect.collidepoint(pos):
                        do_export_pgn()
                        continue

                    # Game Over modal buttons
                    if game_over and show_result_modal:
                        if modal_again.collidepoint(pos):
                            cancel_workers()
                            return "restart"
                        if modal_review.collidepoint(pos):
                            show_result_modal = False
                            continue
                        if modal_menu.collidepoint(pos):
                            cancel_workers()
                            return "menu"
                        continue

                    # Compact review banner buttons when game over & modal dismissed
                    if game_over and not show_result_modal:
                        if banner_again.collidepoint(pos):
                            cancel_workers()
                            return "restart"
                        if banner_menu.collidepoint(pos):
                            cancel_workers()
                            return "menu"

                    # Promotion choice modal
                    if pending_promotion is not None:
                        start_sq, end_sq, _ = pending_promotion
                        _, promo_tiles = get_promotion_card_layout(BOARD_X, BOARD_Y, BOARD_SIZE)
                        picked = None
                        for pt, tile_r in promo_tiles:
                            if tile_r.collidepoint(pos):
                                picked = pt
                                break
                        if picked is not None:
                            for m in valid_moves:
                                if (
                                    (m.start_row, m.start_col) == start_sq
                                    and (m.end_row, m.end_col) == end_sq
                                    and m.promotion_piece == picked
                                ):
                                    apply_move(m, animate=False)
                                    break
                        else:
                            pending_promotion = None
                        continue

                    # Board interaction (only when live & human turn & not game over)
                    if not game_over and is_human_turn():
                        sq = self.screen_to_board(pos[0], pos[1], flipped)
                        if sq is None:
                            sq_selected = None
                            continue
                        if not is_live_view():
                            step_view(len(gs.move_log))
                            continue

                        r, c = sq
                        piece = gs.board[r][c]
                        ally = "w" if gs.white_to_move else "b"

                        if sq_selected is not None and sq_selected != sq:
                            if try_human_move(sq_selected, sq):
                                continue

                        if piece != EMPTY and piece[0] == ally:
                            sq_selected = sq
                            dragging = True
                            drag_piece = piece
                            drag_origin = sq
                            drag_pos = pos
                        else:
                            sq_selected = None

                elif e.type == p.MOUSEMOTION and dragging:
                    drag_pos = e.pos

                elif e.type == p.MOUSEBUTTONUP and e.button == 1 and dragging:
                    dragging = False
                    drop_sq = self.screen_to_board(e.pos[0], e.pos[1], flipped)
                    origin = drag_origin
                    drag_piece = None
                    drag_origin = None
                    if drop_sq is not None and origin is not None and drop_sq != origin:
                        if not try_human_move(origin, drop_sq):
                            sq_selected = origin

            # Record leaderboard win once
            if game_over and not result_saved and game_mode == "PVAI":
                if winner_side == settings["side"]:
                    add_leaderboard_result(
                        engine.get_difficulty_name(),
                        settings["time_mode"],
                        final_duration,
                        settings["side"],
                    )
                result_saved = True

            # ----------------------------------------------------------
            # Render Frame
            # ----------------------------------------------------------
            self.screen.fill(BG)
            hovered_any = False
            tooltip_target = None

            # Select displayed snapshot (live or replay)
            disp_board, disp_last_move, disp_in_check, disp_king_pos = snapshots[view_ply]

            # 1. Smooth Rounded Eval Bar
            eval_rect = p.Rect(EVAL_X, BOARD_Y, EVAL_BAR_WIDTH, BOARD_SIZE)
            draw_eval_bar(self.screen, eval_rect, eval_display_ratio, eval_cp, flipped=flipped)

            # 2. Top & Bottom Integrated Player Bars (Name + Avatar + Captured Pieces + Clock)
            cap_w, cap_b, mat_diff = compute_captured_and_material(disp_board)
            w_name = "Bạn (Trắng)" if (game_mode == "PVAI" and human_white) else ("Trắng" if game_mode == "PVP" else f"AI • {engine.get_difficulty_name()}")
            b_name = "Bạn (Đen)" if (game_mode == "PVAI" and human_black) else ("Đen" if game_mode == "PVP" else f"AI • {engine.get_difficulty_name()}")
            w_clk = format_clock(white_time) if timed else None
            b_clk = format_clock(black_time) if timed else None

            top_bar_rect = p.Rect(BOARD_X, OUTER_PAD, BOARD_SIZE, PLAYER_BAR_HEIGHT)
            bot_bar_rect = p.Rect(BOARD_X, BOARD_Y + BOARD_SIZE + BOARD_GAP, BOARD_SIZE, PLAYER_BAR_HEIGHT)

            w_active = (not game_over) and gs.white_to_move
            b_active = (not game_over) and (not gs.white_to_move)
            if not flipped:
                draw_player_bar(self.screen, top_bar_rect, b_name, not human_black, False, b_active, cap_b, max(0, -mat_diff), self.mini_images, b_clk, timed and black_time < 20)
                draw_player_bar(self.screen, bot_bar_rect, w_name, not human_white, True, w_active, cap_w, max(0, mat_diff), self.mini_images, w_clk, timed and white_time < 20)
            else:
                draw_player_bar(self.screen, top_bar_rect, w_name, not human_white, True, w_active, cap_w, max(0, mat_diff), self.mini_images, w_clk, timed and white_time < 20)
                draw_player_bar(self.screen, bot_bar_rect, b_name, not human_black, False, b_active, cap_b, max(0, -mat_diff), self.mini_images, b_clk, timed and black_time < 20)

            # 3. Board Frame Bezel, Squares, Highlights, Pieces, Hint Arrow
            bezel = p.Rect(BOARD_X - 2, BOARD_Y - 2, BOARD_SIZE + 4, BOARD_SIZE + 4)
            p.draw.rect(self.screen, BORDER_BRIGHT, bezel, 2, border_radius=4)

            self.draw_board(flipped)
            self.draw_highlights(
                board=disp_board,
                last_move=disp_last_move,
                in_check=disp_in_check,
                king_pos=disp_king_pos,
                valid_moves=valid_moves if is_live_view() and not game_over else [],
                sq_selected=sq_selected if is_live_view() else None,
                white_to_move=gs.white_to_move,
                flipped=flipped,
            )
            self.draw_pieces(disp_board, flipped, skip_sq=drag_origin if dragging else None)

            if hint_move is not None and is_live_view():
                sx, sy = self.board_to_screen(hint_move.start_row, hint_move.start_col, flipped)
                ex, ey = self.board_to_screen(hint_move.end_row, hint_move.end_col, flipped)
                draw_arrow(
                    self.screen,
                    (sx + SQ_SIZE // 2, sy + SQ_SIZE // 2),
                    (ex + SQ_SIZE // 2, ey + SQ_SIZE // 2),
                    HINT_COLOR,
                )

            if dragging and drag_piece is not None:
                # Subtle drop shadow + lifted 1.14x piece under cursor
                sh_surf = p.Surface((SQ_SIZE, SQ_SIZE), p.SRCALPHA)
                p.draw.ellipse(sh_surf, (0, 0, 0, 80), p.Rect(14, 48, SQ_SIZE - 28, 16))
                self.screen.blit(sh_surf, (drag_pos[0] - SQ_SIZE // 2, drag_pos[1] - SQ_SIZE // 2 + 8))
                d_img = self.drag_images[drag_piece]
                self.screen.blit(d_img, d_img.get_rect(center=drag_pos))

            # Replay banner if viewing historical ply
            if not is_live_view() and not show_result_modal:
                rep_banner = p.Rect(BOARD_X + 76, BOARD_Y + 10, BOARD_SIZE - 152, 30)
                p.draw.rect(self.screen, p.Color("#2a2210"), rep_banner, border_radius=8)
                p.draw.rect(self.screen, GOLD, rep_banner, 1, border_radius=8)
                draw_text(
                    self.screen,
                    f"Đang xem lại nước {view_ply}/{len(gs.move_log)}  •  Bấm >| để về hiện tại",
                    12,
                    GOLD,
                    center=rep_banner.center,
                    bold=True,
                )
            elif game_over and not show_result_modal:
                # Compact non-blocking endgame review banner
                end_banner = p.Rect(BOARD_X + 8, BOARD_Y + 6, BOARD_SIZE - 16, 36)
                p.draw.rect(self.screen, p.Color("#182030"), end_banner, border_radius=8)
                p.draw.rect(self.screen, ACCENT, end_banner, 1, border_radius=8)
                draw_text(self.screen, result_subtitle, 12, WHITE, midleft=(end_banner.x + 12, end_banner.centery), bold=True)
                hovered_any |= draw_button(self.screen, banner_again, "Chơi lại", selected=True, font_size=11, radius=6)
                hovered_any |= draw_button(self.screen, banner_menu, "Menu", ghost=True, font_size=11, radius=6)

            if pending_promotion is not None:
                _, _, color = pending_promotion
                draw_promotion_modal(self.screen, BOARD_X, BOARD_Y, BOARD_SIZE, color, self.images)

            # 4. Right Side Panel (Opening Badge, AI Telemetry, Interactive Scrollable Move Log)
            ai_busy = ai_thread is not None
            live_think = (time.perf_counter() - ai_start_ts) if ai_busy else ai_thinking_sec
            move_click_rects = self.draw_side_panel(
                gs=gs,
                settings=settings,
                engine=engine,
                game_over=game_over,
                result_subtitle=result_subtitle,
                opening_name=opening_name,
                ai_busy=ai_busy,
                ai_thinking=live_think,
                ai_nodes=ai_nodes,
                ai_depth=ai_depth,
                ai_last_move=ai_last_move,
                ai_from_book=ai_from_book,
                move_scroll=move_scroll,
                view_ply=view_ply,
            )

            # Header small icon buttons
            if draw_icon_button(self.screen, theme_btn_rect, "palette", icon_size=16):
                hovered_any = True
                tooltip_target = (theme_btn_rect, f"Chủ đề: {BOARD_THEMES[self.theme_idx][0]} (T)")
            if draw_icon_button(self.screen, sound_rect, "sound_on" if self.sound.enabled else "sound_off", active=self.sound.enabled, icon_size=16):
                hovered_any = True
                tooltip_target = (sound_rect, "Tắt âm thanh (M)" if self.sound.enabled else "Bật âm thanh (M)")

            # Replay Nav buttons
            can_back = view_ply > 0
            can_fwd = view_ply < len(gs.move_log)
            if draw_icon_button(self.screen, nav_first, "step_first", disabled=not can_back, icon_size=14):
                hovered_any = True
                tooltip_target = (nav_first, "Về nước đầu (Home)")
            if draw_icon_button(self.screen, nav_prev, "step_prev", disabled=not can_back, icon_size=14):
                hovered_any = True
                tooltip_target = (nav_prev, "Lùi 1 nước (←)")
            if draw_icon_button(self.screen, nav_next, "step_next", disabled=not can_fwd, icon_size=14):
                hovered_any = True
                tooltip_target = (nav_next, "Tiến 1 nước (→)")
            if draw_icon_button(self.screen, nav_last, "step_last", disabled=not can_fwd, icon_size=14):
                hovered_any = True
                tooltip_target = (nav_last, "Về thế cờ hiện tại (End)")

            # Toolbar Row 1 & 2 (Icon + crisp Vietnamese label)
            if draw_icon_button(self.screen, undo_rect, "undo", "Hoàn tác", disabled=(len(gs.move_log) == 0), icon_size=15):
                hovered_any = True
                tooltip_target = (undo_rect, "Hoàn tác nước đi (Z)")
            if draw_icon_button(self.screen, hint_rect, "hint", "Gợi ý", disabled=(game_over or not is_human_turn()), icon_size=15):
                hovered_any = True
                tooltip_target = (hint_rect, "AI gợi ý nước đi tốt nhất (H)")
            if draw_icon_button(self.screen, flip_rect, "flip", "Lật bàn", icon_size=15):
                hovered_any = True
                tooltip_target = (flip_rect, "Xoay góc nhìn Trắng / Đen (F)")

            if draw_icon_button(self.screen, pgn_rect, "pgn", "Xuất PGN", icon_size=15):
                hovered_any = True
                tooltip_target = (pgn_rect, "Lưu ván cờ ra file .pgn (P)")
            if draw_icon_button(self.screen, restart_rect, "restart", "Chơi lại", icon_size=15):
                hovered_any = True
                tooltip_target = (restart_rect, "Khởi động ván mới (R)")
            if draw_icon_button(self.screen, menu_rect, "menu", "Menu", icon_size=15):
                hovered_any = True
                tooltip_target = (menu_rect, "Quay về Menu chính (ESC)")

            # Toast notification
            if toast_msg and time.perf_counter() < toast_until:
                toast_rect = p.Rect(BOARD_X + 76, BOARD_Y + BOARD_SIZE - 44, BOARD_SIZE - 152, 34)
                draw_shadow(self.screen, toast_rect, radius=8, offset_y=3, spread=4, alpha=70)
                p.draw.rect(self.screen, p.Color("#141924"), toast_rect, border_radius=8)
                p.draw.rect(self.screen, ACCENT, toast_rect, 1, border_radius=8)
                draw_text(self.screen, toast_msg, 12, WHITE, center=toast_rect.center, bold=True)

            # Endgame Summary Modal
            if game_over and show_result_modal:
                hovered_any |= self.draw_result_overlay(
                    winner_side=winner_side,
                    title=result_title,
                    subtitle=result_subtitle,
                    settings=settings,
                    engine=engine,
                    total_moves=(len(gs.move_log) + 1) // 2,
                    duration_sec=final_duration,
                    again_rect=modal_again,
                    review_rect=modal_review,
                    menu_rect=modal_menu,
                )

            if tooltip_target is not None:
                draw_tooltip(self.screen, tooltip_target[0], tooltip_target[1])

            # Hand cursor when hovering friendly piece on live board
            if not hovered_any and not game_over and is_human_turn() and is_live_view() and pending_promotion is None:
                sq_h = self.screen_to_board(*p.mouse.get_pos(), flipped)
                if sq_h is not None:
                    pc = gs.board[sq_h[0]][sq_h[1]]
                    if pc != EMPTY and pc[0] == ("w" if gs.white_to_move else "b"):
                        hovered_any = True

            self._set_cursor(hovered_any)
            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Board & Panel Rendering Helpers
    # ------------------------------------------------------------------
    def draw_board(self, flipped: bool):
        _, light_col, dark_col, _ = BOARD_THEMES[self.theme_idx]
        for r in range(8):
            for c in range(8):
                sx, sy = self.board_to_screen(r, c, flipped)
                color = light_col if (r + c) % 2 == 0 else dark_col
                p.draw.rect(self.screen, color, p.Rect(sx, sy, SQ_SIZE, SQ_SIZE))

        for i in range(8):
            row = 7 - i if flipped else i
            col = 7 - i if flipped else i
            rank_col = dark_col if (row + (7 if flipped else 0)) % 2 == 0 else light_col
            file_col = dark_col if ((0 if flipped else 7) + col) % 2 == 0 else light_col
            draw_text(
                self.screen, ROWS_TO_RANKS[row], 11, rank_col,
                pos=(BOARD_X + 4, BOARD_Y + i * SQ_SIZE + 3), bold=True,
            )
            draw_text(
                self.screen, COLS_TO_FILES[col], 11, file_col,
                right_pos=(BOARD_X + (i + 1) * SQ_SIZE - 4, BOARD_Y + BOARD_SIZE - 16), bold=True,
            )

    def draw_highlights(
        self,
        board,
        last_move,
        in_check: bool,
        king_pos,
        valid_moves: list,
        sq_selected,
        white_to_move: bool,
        flipped: bool,
    ):
        _, _, _, last_col = BOARD_THEMES[self.theme_idx]
        surf = p.Surface((SQ_SIZE, SQ_SIZE), p.SRCALPHA)

        if last_move is not None:
            surf.fill(last_col)
            self.screen.blit(surf, self.board_to_screen(last_move.start_row, last_move.start_col, flipped))
            self.screen.blit(surf, self.board_to_screen(last_move.end_row, last_move.end_col, flipped))

        if in_check and king_pos is not None:
            surf.fill((239, 68, 68, 155))
            self.screen.blit(surf, self.board_to_screen(king_pos[0], king_pos[1], flipped))

        if sq_selected is not None:
            sr, sc = sq_selected
            if board[sr][sc][0] == ("w" if white_to_move else "b"):
                surf.fill((59, 130, 246, 120))
                self.screen.blit(surf, self.board_to_screen(sr, sc, flipped))

                dot = get_legal_dot_surface(SQ_SIZE)
                ring = get_capture_ring_surface(SQ_SIZE)
                seen = set()
                for mv in valid_moves:
                    if mv.start_row == sr and mv.start_col == sc:
                        target = (mv.end_row, mv.end_col)
                        if target in seen:
                            continue
                        seen.add(target)
                        tx, ty = self.board_to_screen(mv.end_row, mv.end_col, flipped)
                        self.screen.blit(ring if mv.is_capture else dot, (tx, ty))

    def draw_pieces(self, board, flipped: bool, skip_sq=None):
        pad = (SQ_SIZE - PIECE_DRAW_SIZE) // 2
        for r in range(8):
            for c in range(8):
                if skip_sq is not None and (r, c) == skip_sq:
                    continue
                piece = board[r][c]
                if piece != EMPTY:
                    sx, sy = self.board_to_screen(r, c, flipped)
                    self.screen.blit(self.images[piece], (sx + pad, sy + pad))

    def animate_move(self, move, board, flipped: bool):
        sx0, sy0 = self.board_to_screen(move.start_row, move.start_col, flipped)
        sx1, sy1 = self.board_to_screen(move.end_row, move.end_col, flipped)
        pad = (SQ_SIZE - PIECE_DRAW_SIZE) // 2
        frames = 9
        _, light_col, dark_col, _ = BOARD_THEMES[self.theme_idx]

        for frame in range(1, frames + 1):
            t = frame / frames
            # Smooth ease-out quadratic interpolation
            eased = 1.0 - (1.0 - t) * (1.0 - t)
            cur_x = sx0 + (sx1 - sx0) * eased
            cur_y = sy0 + (sy1 - sy0) * eased

            self.draw_board(flipped)
            self.draw_pieces(board, flipped, skip_sq=(move.end_row, move.end_col))

            if move.piece_captured != EMPTY:
                if move.is_en_passant:
                    cx, cy = self.board_to_screen(move.start_row, move.end_col, flipped)
                    self.screen.blit(self.images[move.piece_captured], (cx + pad, cy + pad))
                else:
                    sq_col = light_col if (move.end_row + move.end_col) % 2 == 0 else dark_col
                    p.draw.rect(self.screen, sq_col, p.Rect(sx1, sy1, SQ_SIZE, SQ_SIZE))
                    self.screen.blit(self.images[move.piece_captured], (sx1 + pad, sy1 + pad))

            self.screen.blit(self.images[move.piece_moved], (cur_x + pad, cur_y + pad))
            p.display.flip()
            self.clock.tick(120)

    def draw_side_panel(
        self,
        gs: GameState,
        settings: dict,
        engine: SearchEngine,
        game_over: bool,
        result_subtitle: str,
        opening_name: str,
        ai_busy: bool,
        ai_thinking: float,
        ai_nodes: int,
        ai_depth: int,
        ai_last_move: str,
        ai_from_book: bool,
        move_scroll: int,
        view_ply: int,
    ) -> list[tuple[int, p.Rect]]:
        p.draw.rect(self.screen, PANEL, p.Rect(PANEL_X, 0, PANEL_WIDTH, SCREEN_HEIGHT))
        p.draw.line(self.screen, BORDER, (PANEL_X, 0), (PANEL_X, SCREEN_HEIGHT), 1)

        x = PANEL_X + 16
        pw = PANEL_WIDTH - 32

        # Brand Header
        crown = get_icon("crown", 20, GOLD)
        self.screen.blit(crown, (x, 18))
        draw_text(self.screen, "CHESS AI", 20, WHITE, pos=(x + 26, 14), bold=True)

        mode_map = {"PVAI": "Người vs AI", "PVP": "Người vs Người", "AIVAI": "AI vs AI"}
        mode_lbl = mode_map.get(settings["game_mode"], "")
        if settings["game_mode"] != "PVP":
            subtitle = f"{mode_lbl}  •  {engine.get_difficulty_name()} (D{engine.get_difficulty_depth()})"
        else:
            subtitle = mode_lbl
        draw_text(self.screen, subtitle, 12, ACCENT_HOVER, pos=(x, 48), bold=True)

        # Status Pill
        status_pill = p.Rect(x, 74, pw, 32)
        if game_over:
            p.draw.rect(self.screen, CARD_ACTIVE, status_pill, border_radius=8)
            p.draw.rect(self.screen, GOLD, status_pill, 1, border_radius=8)
            draw_text(self.screen, f"KẾT THÚC • {result_subtitle}", 11, GOLD, center=status_pill.center, bold=True)
        elif ai_busy:
            p.draw.rect(self.screen, CARD_ACTIVE, status_pill, border_radius=8)
            p.draw.rect(self.screen, ACCENT, status_pill, 1, border_radius=8)
            dots = "." * (int(time.perf_counter() * 3) % 4)
            draw_text(self.screen, f"AI đang suy nghĩ{dots} ({ai_thinking:.1f}s)", 12, WHITE, center=status_pill.center, bold=True)
            # Subtle animated progress bar at bottom edge of pill
            prog_w = int((pw - 16) * (0.25 + 0.5 * (0.5 + 0.5 * math.sin(time.perf_counter() * 4.5))))
            p.draw.rect(self.screen, ACCENT_HOVER, p.Rect(x + 8, status_pill.bottom - 3, prog_w, 2), border_radius=1)
        else:
            turn_bg = p.Color("#2b1c20") if gs.in_check else CARD
            turn_bd = DANGER if gs.in_check else BORDER
            p.draw.rect(self.screen, turn_bg, status_pill, border_radius=8)
            p.draw.rect(self.screen, turn_bd, status_pill, 1, border_radius=8)
            side_txt = "Lượt quân TRẮNG" if gs.white_to_move else "Lượt quân ĐEN"
            if gs.in_check:
                side_txt += "  —  ĐANG BỊ CHIẾU!"
            draw_text(self.screen, side_txt, 12, p.Color("#fca5a5") if gs.in_check else TEXT_PRIMARY, center=status_pill.center, bold=True)

        # AI Telemetry Compact Card
        ai_card = p.Rect(x, 118, pw, 86)
        p.draw.rect(self.screen, CARD, ai_card, border_radius=10)
        p.draw.rect(self.screen, BORDER, ai_card, 1, border_radius=10)

        draw_text(self.screen, "Phân tích động cơ AI", 12, TEXT_SECONDARY, pos=(x + 12, ai_card.y + 8), bold=True)
        book_tag = "Opening Book" if ai_from_book else (f"Depth {ai_depth}" if ai_depth else "Sẵn sàng")
        draw_text(self.screen, book_tag, 11, GOLD if ai_from_book else ACCENT_HOVER, right_pos=(ai_card.right - 12, ai_card.y + 9), bold=True)

        nps = int(ai_nodes / ai_thinking) if ai_thinking > 0.001 else 0
        draw_text(self.screen, f"Nước gần nhất: {ai_last_move}", 12, TEXT_PRIMARY, pos=(x + 12, ai_card.y + 34))
        draw_text(self.screen, f"{ai_thinking:.3f}s", 12, TEXT_SECONDARY, right_pos=(ai_card.right - 12, ai_card.y + 34), mono=True)
        draw_text(self.screen, f"Nodes: {ai_nodes:,}", 12, TEXT_SECONDARY, pos=(x + 12, ai_card.y + 56), mono=True)
        draw_text(self.screen, f"{nps:,} n/s", 12, MUTED, right_pos=(ai_card.right - 12, ai_card.y + 56), mono=True)

        # Opening Name Badge + Move History Header
        y_hdr = 216
        draw_text(self.screen, "Biên bản ván cờ", 13, WHITE, pos=(x, y_hdr), bold=True)
        if opening_name:
            badge_w = min(195, max(110, len(opening_name) * 7 + 16))
            op_pill = p.Rect(x + pw - badge_w, y_hdr - 2, badge_w, 22)
            p.draw.rect(self.screen, ACCENT_DARK, op_pill, border_radius=11)
            draw_text(self.screen, opening_name[:25], 10, p.Color("#bfdbfe"), center=op_pill.center, bold=True)

        # Interactive Scrollable Move Log Box
        log_box = p.Rect(x, 244, pw, 290)
        p.draw.rect(self.screen, CARD, log_box, border_radius=10)
        p.draw.rect(self.screen, BORDER, log_box, 1, border_radius=10)

        moves_text = gs.san_log if len(gs.san_log) == len(gs.move_log) else [str(m) for m in gs.move_log]
        rows = []
        for i in range(0, len(moves_text), 2):
            w_m = moves_text[i]
            b_m = moves_text[i + 1] if i + 1 < len(moves_text) else ""
            rows.append((i // 2 + 1, i + 1, w_m, i + 2 if b_m else 0, b_m))

        max_visible = 9
        total_rows = len(rows)
        end_idx = max(0, total_rows - move_scroll)
        start_idx = max(0, end_idx - max_visible)
        visible = rows[start_idx:end_idx]

        click_rects: list[tuple[int, p.Rect]] = []
        if not visible:
            draw_text(self.screen, "Chưa có nước đi nào", 13, MUTED, center=log_box.center)
        else:
            ry = log_box.y + 8
            row_h = 30
            for idx_r, (m_num, w_ply, w_m, b_ply, b_m) in enumerate(visible):
                row_bg_rect = p.Rect(log_box.x + 6, ry, log_box.width - 20, row_h - 2)
                if idx_r % 2 == 1:
                    p.draw.rect(self.screen, CARD_ALT, row_bg_rect, border_radius=5)

                draw_text(self.screen, f"{m_num}.", 12, MUTED, midleft=(log_box.x + 14, ry + row_h // 2 - 1), mono=True)

                # White move cell
                w_rect = p.Rect(log_box.x + 52, ry + 1, 118, row_h - 4)
                if w_ply == view_ply:
                    p.draw.rect(self.screen, ACCENT, w_rect, border_radius=5)
                draw_text(self.screen, w_m, 13, WHITE, midleft=(w_rect.x + 8, w_rect.centery), bold=(w_ply == view_ply), mono=True)
                click_rects.append((w_ply, w_rect))

                # Black move cell
                if b_m:
                    b_rect = p.Rect(log_box.x + 178, ry + 1, 118, row_h - 4)
                    if b_ply == view_ply:
                        p.draw.rect(self.screen, ACCENT, b_rect, border_radius=5)
                    draw_text(self.screen, b_m, 13, WHITE, midleft=(b_rect.x + 8, b_rect.centery), bold=(b_ply == view_ply), mono=True)
                    click_rects.append((b_ply, b_rect))

                ry += row_h

            # Visual Scrollbar indicator on right edge of log box
            if total_rows > max_visible:
                track = p.Rect(log_box.right - 9, log_box.y + 8, 4, log_box.height - 16)
                p.draw.rect(self.screen, SURFACE, track, border_radius=2)
                thumb_h = max(24, int(track.height * (max_visible / total_rows)))
                max_scroll = total_rows - max_visible
                ratio = (max_scroll - move_scroll) / max(1, max_scroll)
                thumb_y = track.y + int((track.height - thumb_h) * ratio)
                p.draw.rect(self.screen, BORDER_BRIGHT, p.Rect(track.x, thumb_y, 4, thumb_h), border_radius=2)

        return click_rects

    def draw_result_overlay(
        self,
        winner_side: str,
        title: str,
        subtitle: str,
        settings: dict,
        engine: SearchEngine,
        total_moves: int,
        duration_sec: float,
        again_rect: p.Rect,
        review_rect: p.Rect,
        menu_rect: p.Rect,
    ) -> bool:
        overlay = p.Surface((BOARD_SIZE, BOARD_SIZE), p.SRCALPHA)
        overlay.fill((6, 9, 15, 175))
        self.screen.blit(overlay, (BOARD_X, BOARD_Y))

        cx = BOARD_X + BOARD_SIZE // 2
        cy = BOARD_Y + BOARD_SIZE // 2
        box = p.Rect(cx - 200, cy - 134, 400, 268)
        draw_shadow(self.screen, box, radius=16, offset_y=10, spread=12, alpha=125)
        p.draw.rect(self.screen, SURFACE, box, border_radius=16)

        if winner_side == "DRAW":
            accent_c = GOLD
        elif settings["game_mode"] == "PVAI":
            accent_c = SUCCESS if winner_side == settings["side"] else DANGER
        else:
            accent_c = SUCCESS
        p.draw.rect(self.screen, accent_c, box, 2, border_radius=16)

        # Trophy / Crown icon badge
        ico = get_icon("trophy" if accent_c != DANGER else "crown", 34, accent_c)
        self.screen.blit(ico, ico.get_rect(center=(cx, box.y + 36)))

        draw_text(self.screen, title, 28, accent_c, center=(cx, box.y + 78), bold=True)
        draw_text(self.screen, subtitle, 13, TEXT_PRIMARY, center=(cx, box.y + 110), bold=True)

        # Match summary stats strip
        stats_box = p.Rect(box.x + 22, box.y + 132, box.width - 44, 50)
        p.draw.rect(self.screen, CARD, stats_box, border_radius=9)
        p.draw.rect(self.screen, BORDER, stats_box, 1, border_radius=9)

        col_w = stats_box.width // 3
        stat_cols = [
            ("SỐ NƯỚC", str(total_moves)),
            ("THỜI LƯỢNG", format_elapsed(duration_sec)),
            ("ĐỐI THỦ", engine.get_difficulty_name() if settings["game_mode"] != "PVP" else "2 Người"),
        ]
        for i, (k, v) in enumerate(stat_cols):
            sx = stats_box.x + col_w * i + col_w // 2
            draw_text(self.screen, k, 10, MUTED, center=(sx, stats_box.y + 15), bold=True)
            draw_text(self.screen, v, 13, WHITE, center=(sx, stats_box.y + 34), bold=True, mono=(i < 2))

        hovered = False
        hovered |= draw_button(self.screen, again_rect, "Chơi lại", selected=True, font_size=13, icon_name="restart")
        hovered |= draw_button(self.screen, review_rect, "Xem bàn cờ", font_size=13, icon_name="eye")
        hovered |= draw_button(self.screen, menu_rect, "Menu", ghost=True, font_size=13)
        return hovered
