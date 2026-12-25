"""Main Pygame Chess application with non-blocking AI threads, Drag & Drop, Eval Bar, and FIDE rules."""

from datetime import datetime
import json
import math
import os
import random
import threading
import time

import pygame as p

from ai.evaluation import evaluate_board
from ai.search import DIFFICULTIES, SearchEngine, SearchResult
from chess_engine.board import GameState
from chess_engine.constants import COLS_TO_FILES, EMPTY, ROWS_TO_RANKS
from chess_engine.fen_pgn import export_pgn
from ui.sound import SoundManager
from ui.theme import (
    ACCENT,
    BG,
    BOARD_SIZE,
    BOARD_THEMES,
    BOARD_X,
    BOARD_Y,
    BORDER,
    CARD,
    DANGER,
    EVAL_BAR_WIDTH,
    GOLD,
    HINT_COLOR,
    MAX_FPS,
    MUTED,
    PANEL,
    PANEL_WIDTH,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SQ_SIZE,
    SUCCESS,
    WHITE,
)
from ui.widgets import (
    compute_captured_and_material,
    draw_arrow,
    draw_button,
    draw_captured_strip,
    draw_eval_bar,
    draw_promotion_modal,
    draw_text,
    get_promotion_rects,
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
            "side": side,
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
    """Top-level Pygame Chess application controller."""

    def __init__(self):
        self.screen = None
        self.clock = None
        self.images: dict[str, p.Surface] = {}
        self.mini_images: dict[str, p.Surface] = {}
        self.sound: SoundManager | None = None
        self.theme_idx = 0
        self.show_eval_bar = True

    def init_pygame(self):
        p.init()
        p.display.set_caption("Minimax Chess Engine — Pro AI Edition")
        self.screen = p.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = p.time.Clock()
        self.sound = SoundManager()
        self.load_images()

    def load_images(self):
        pieces = [
            "wp", "wR", "wN", "wB", "wQ", "wK",
            "bp", "bR", "bN", "bB", "bQ", "bK",
        ]
        for piece in pieces:
            path = os.path.join(ASSETS_IMAGES_DIR, piece + ".png")
            raw = p.image.load(path).convert_alpha()
            self.images[piece] = p.transform.smoothscale(raw, (SQ_SIZE, SQ_SIZE))
            self.mini_images[piece] = p.transform.smoothscale(raw, (20, 20))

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
    # Menus
    # ------------------------------------------------------------------
    def main_menu(self) -> str:
        cx = SCREEN_WIDTH // 2
        play_rect = p.Rect(cx - 155, 200, 310, 56)
        rank_rect = p.Rect(cx - 155, 272, 310, 56)
        guide_rect = p.Rect(cx - 155, 344, 310, 56)
        quit_rect = p.Rect(cx - 155, 416, 310, 56)

        while True:
            self.screen.fill(BG)
            draw_text(self.screen, "MINIMAX CHESS AI", 44, WHITE, center=(cx, 92), bold=True)
            draw_text(
                self.screen,
                "NEGAMAX  •  ALPHA-BETA  •  QUIESCENCE  •  OPENING BOOK",
                14,
                ACCENT,
                center=(cx, 138),
                bold=True,
            )

            draw_button(self.screen, play_rect, "Chơi mới", selected=True, font_size=17)
            draw_button(self.screen, rank_rect, "Bảng xếp hạng", font_size=17)
            draw_button(self.screen, guide_rect, "Hướng dẫn & Phím tắt", font_size=17)
            draw_button(self.screen, quit_rect, "Thoát", danger=True, font_size=17)

            draw_text(
                self.screen,
                "FIDE Rules 100%  |  Đa luồng không đơ UI  |  Hỗ trợ kéo-thả & PGN",
                12,
                MUTED,
                center=(cx, SCREEN_HEIGHT - 36),
            )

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

    def setup_menu(self):
        game_mode = "PVAI"  # PVAI, PVP, AIVAI
        difficulty = 2
        time_idx = 1  # Default 5 MIN
        side = "WHITE"

        left = 120
        while True:
            self.screen.fill(BG)
            draw_text(
                self.screen,
                "THIẾT LẬP TRẬN ĐẤU",
                30,
                WHITE,
                center=(SCREEN_WIDTH // 2, 46),
                bold=True,
            )

            # Row 1: Game Mode
            draw_text(self.screen, "Chế độ chơi", 15, MUTED, pos=(left, 90), bold=True)
            m_pvai = p.Rect(left, 116, 220, 44)
            m_pvp = p.Rect(left + 240, 116, 220, 44)
            m_aiai = p.Rect(left + 480, 116, 220, 44)
            draw_button(self.screen, m_pvai, "Người vs AI", game_mode == "PVAI")
            draw_button(self.screen, m_pvp, "Người vs Người", game_mode == "PVP")
            draw_button(self.screen, m_aiai, "AI vs AI (Demo)", game_mode == "AIVAI")

            # Row 2: Difficulty (applicable to PVAI / AIVAI)
            draw_text(self.screen, "Độ khó AI", 15, MUTED, pos=(left, 178), bold=True)
            d_rects = []
            diff_labels = [
                (1, "EASY (D2)"),
                (2, "NORMAL (D3)"),
                (3, "HARD (D4)"),
                (4, "MASTER (D6)"),
            ]
            for idx, (lvl, lbl) in enumerate(diff_labels):
                r = p.Rect(left + idx * 178, 204, 166, 44)
                d_rects.append((lvl, r))
                draw_button(
                    self.screen,
                    r,
                    lbl,
                    selected=(difficulty == lvl and game_mode != "PVP"),
                    disabled=(game_mode == "PVP"),
                    font_size=14,
                )

            # Row 3: Time Control
            draw_text(self.screen, "Thời gian", 15, MUTED, pos=(left, 266), bold=True)
            t_rects = []
            for idx, (_, _, _, lbl) in enumerate(TIME_MODES):
                r = p.Rect(left + idx * 178, 292, 166, 44)
                t_rects.append((idx, r))
                draw_button(self.screen, r, lbl, selected=(time_idx == idx), font_size=14)

            # Row 4: Side (PVAI) & Board Theme
            draw_text(self.screen, "Chọn phe (Người vs AI)", 15, MUTED, pos=(left, 354), bold=True)
            s_white = p.Rect(left, 380, 130, 44)
            s_black = p.Rect(left + 142, 380, 130, 44)
            s_rand = p.Rect(left + 284, 380, 146, 44)
            draw_button(self.screen, s_white, "Trắng", side == "WHITE" and game_mode == "PVAI", disabled=(game_mode != "PVAI"))
            draw_button(self.screen, s_black, "Đen", side == "BLACK" and game_mode == "PVAI", disabled=(game_mode != "PVAI"))
            draw_button(self.screen, s_rand, "Ngẫu nhiên", side == "RANDOM" and game_mode == "PVAI", disabled=(game_mode != "PVAI"))

            draw_text(self.screen, "Giao diện bàn cờ", 15, MUTED, pos=(left + 465, 354), bold=True)
            theme_rect = p.Rect(left + 465, 380, 235, 44)
            theme_name = BOARD_THEMES[self.theme_idx][0]
            draw_button(self.screen, theme_rect, f"Chủ đề: {theme_name}")

            # Footer actions
            back_rect = p.Rect(left, 495, 200, 50)
            start_rect = p.Rect(left + 500, 495, 200, 50)
            draw_button(self.screen, back_rect, "Quay lại", font_size=16)
            draw_button(self.screen, start_rect, "Bắt đầu", selected=True, font_size=16)

            for e in p.event.get():
                if e.type == p.QUIT:
                    return None
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return "back"
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                    pos = e.pos
                    if m_pvai.collidepoint(pos):
                        game_mode = "PVAI"
                    elif m_pvp.collidepoint(pos):
                        game_mode = "PVP"
                    elif m_aiai.collidepoint(pos):
                        game_mode = "AIVAI"
                    elif theme_rect.collidepoint(pos):
                        self.theme_idx = (self.theme_idx + 1) % len(BOARD_THEMES)
                    elif back_rect.collidepoint(pos):
                        return "back"
                    elif start_rect.collidepoint(pos):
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
                            for lvl, r in d_rects:
                                if r.collidepoint(pos):
                                    difficulty = lvl
                        for idx, r in t_rects:
                            if r.collidepoint(pos):
                                time_idx = idx
                        if game_mode == "PVAI":
                            if s_white.collidepoint(pos):
                                side = "WHITE"
                            elif s_black.collidepoint(pos):
                                side = "BLACK"
                            elif s_rand.collidepoint(pos):
                                side = "RANDOM"

            p.display.flip()
            self.clock.tick(MAX_FPS)

    def show_leaderboard(self):
        back = p.Rect(SCREEN_WIDTH // 2 - 110, SCREEN_HEIGHT - 78, 220, 46)
        while True:
            self.screen.fill(BG)
            draw_text(
                self.screen, "BẢNG XẾP HẠNG", 32, GOLD,
                center=(SCREEN_WIDTH // 2, 48), bold=True,
            )
            draw_text(
                self.screen, "Lưu các trận người chơi thắng AI (xếp theo độ khó & thời gian)",
                13, MUTED, center=(SCREEN_WIDTH // 2, 82),
            )

            headers = ["#", "ĐỘ KHÓ", "THỜI GIAN", "PHE", "HOÀN THÀNH"]
            xs = [150, 235, 405, 575, 705]
            for x, h in zip(xs, headers):
                draw_text(self.screen, h, 13, WHITE, pos=(x, 120), bold=True)

            data = load_leaderboard()[:10]
            if not data:
                draw_text(
                    self.screen, "Chưa có kết quả chiến thắng nào.",
                    18, MUTED, center=(SCREEN_WIDTH // 2, 290),
                )
            else:
                y = 158
                for i, item in enumerate(data, 1):
                    vals = [
                        i,
                        item.get("difficulty", ""),
                        item.get("mode", ""),
                        item.get("side", ""),
                        format_elapsed(float(item.get("time", 0))),
                    ]
                    for x, val in zip(xs, vals):
                        draw_text(self.screen, val, 14, WHITE, pos=(x, y))
                    y += 34

            draw_button(self.screen, back, "Quay lại")

            for e in p.event.get():
                if e.type == p.QUIT:
                    return
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1 and back.collidepoint(e.pos):
                    return

            p.display.flip()
            self.clock.tick(MAX_FPS)

    def show_guide(self):
        lines = [
            "• Click quân cờ rồi click ô đích — hoặc KÉO-THẢ trực tiếp để đi quân.",
            "• Khi tốt đến hàng cuối, hộp thoại chọn phong cấp (Hậu/Xe/Tượng/Mã) sẽ hiện ra.",
            "• Phím Z / nút UNDO: Hoàn tác nước đi (tự hủy tiến trình AI nếu đang suy nghĩ).",
            "• Phím H / nút HINT: AI gợi ý nước đi tốt nhất bằng mũi tên vàng trên bàn cờ.",
            "• Phím F / nút FLIP: Xoay góc nhìn bàn cờ Trắng / Đen.",
            "• Phím P / nút PGN: Xuất toàn bộ ván cờ sang file PGN trong thư mục exports/.",
            "• Phím T: Đổi chủ đề màu bàn cờ  |  Phím M: Bật/tắt âm thanh.",
            "• Phím R: Chơi lại  |  Phím ESC: Về Menu chính.",
            "• Đầy đủ luật FIDE: Nhập thành, Bắt tốt qua đường, Hòa 3 lần lặp, 50 nước, Thiếu quân.",
        ]
        back = p.Rect(SCREEN_WIDTH // 2 - 110, SCREEN_HEIGHT - 78, 220, 46)

        while True:
            self.screen.fill(BG)
            draw_text(
                self.screen, "HƯỚNG DẪN & PHÍM TẮT", 30, WHITE,
                center=(SCREEN_WIDTH // 2, 52), bold=True,
            )

            y = 112
            for line in lines:
                draw_text(self.screen, line, 15, MUTED, pos=(95, y))
                y += 44

            draw_button(self.screen, back, "Quay lại")

            for e in p.event.get():
                if e.type == p.QUIT:
                    return
                if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                    return
                if e.type == p.MOUSEBUTTONDOWN and e.button == 1 and back.collidepoint(e.pos):
                    return

            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Gameplay Loop (Non-Blocking Multi-threaded AI)
    # ------------------------------------------------------------------
    def play_game(self, settings: dict) -> str:
        game_mode = settings["game_mode"]
        engine = SearchEngine(difficulty=settings["difficulty"])
        hint_engine = SearchEngine(difficulty=max(2, settings["difficulty"]))

        gs = GameState()
        valid_moves = gs.get_valid_moves()

        human_white = (game_mode == "PVP") or (
            game_mode == "PVAI" and settings["side"] == "WHITE"
        )
        human_black = (game_mode == "PVP") or (
            game_mode == "PVAI" and settings["side"] == "BLACK"
        )
        flipped = game_mode == "PVAI" and settings["side"] == "BLACK"

        timed = settings["base_seconds"] > 0
        white_time = float(settings["base_seconds"])
        black_time = float(settings["base_seconds"])
        increment = float(settings["increment"])

        game_over = False
        result_text = ""
        pgn_result = "*"
        result_saved = False

        # Selection, drag & promotion states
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

        # Stats & display
        eval_cp = 0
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

        # Panel button layout
        px = BOARD_X + BOARD_SIZE + 18
        btn_w = 96
        btn_h = 34
        row1_y = SCREEN_HEIGHT - 86
        row2_y = SCREEN_HEIGHT - 44

        flip_rect = p.Rect(px, row1_y, btn_w, btn_h)
        hint_rect = p.Rect(px + 104, row1_y, btn_w, btn_h)
        pgn_rect = p.Rect(px + 208, row1_y, btn_w, btn_h)

        menu_rect = p.Rect(px, row2_y, btn_w, btn_h)
        restart_rect = p.Rect(px + 104, row2_y, btn_w, btn_h)
        undo_rect = p.Rect(px + 208, row2_y, btn_w, btn_h)

        sound_rect = p.Rect(px + 240, 12, 64, 28)
        theme_btn_rect = p.Rect(px + 168, 12, 66, 28)

        again_rect = p.Rect(BOARD_X + BOARD_SIZE // 2 - 132, BOARD_Y + BOARD_SIZE // 2 + 56, 124, 42)
        home_rect = p.Rect(BOARD_X + BOARD_SIZE // 2 + 8, BOARD_Y + BOARD_SIZE // 2 + 56, 124, 42)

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
            return (gs.white_to_move and human_white) or (
                (not gs.white_to_move) and human_black
            )

        def check_game_end():
            nonlocal game_over, result_text, pgn_result
            if gs.checkmate:
                game_over = True
                if gs.white_to_move:
                    result_text = "BLACK WIN - CHECKMATE"
                    pgn_result = "0-1"
                else:
                    result_text = "WHITE WIN - CHECKMATE"
                    pgn_result = "1-0"
                self.sound.play("game_over")
            elif gs.is_draw():
                game_over = True
                result_text = f"DRAW - {gs.draw_reason}"
                pgn_result = "1/2-1/2"
                self.sound.play("game_over")

        def apply_move(move, animate=True):
            nonlocal valid_moves, sq_selected, dragging, drag_piece, drag_origin
            nonlocal pending_promotion, hint_move, eval_cp, last_tick
            nonlocal white_time, black_time, move_scroll

            mover_was_white = gs.white_to_move
            next_moves = gs.make_move(move, record_san=True, valid_moves=valid_moves)

            # Apply Fischer increment to the side that just moved
            if timed and increment > 0:
                if mover_was_white:
                    white_time += increment
                else:
                    black_time += increment

            if animate:
                self.animate_move(move, gs.board, flipped)
                last_tick = time.perf_counter()

            valid_moves = next_moves
            sq_selected = None
            dragging = False
            drag_piece = None
            drag_origin = None
            pending_promotion = None
            hint_move = None
            move_scroll = 0

            # Play appropriate sound effect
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
                if (m.start_row, m.start_col) == start_sq
                and (m.end_row, m.end_col) == end_sq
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
            nonlocal valid_moves, game_over, result_text, pgn_result, result_saved
            nonlocal sq_selected, pending_promotion, eval_cp, last_tick
            if not gs.move_log:
                return
            cancel_workers()

            if game_mode == "PVAI":
                # Undo back to the human's turn cleanly
                gs.undo_move()
                if gs.move_log and not is_human_turn():
                    gs.undo_move()
            else:
                gs.undo_move()

            valid_moves = gs.get_valid_moves()
            game_over = False
            result_text = ""
            pgn_result = "*"
            result_saved = False
            sq_selected = None
            pending_promotion = None
            eval_cp = evaluate_board(gs)
            last_tick = time.perf_counter()

        def trigger_hint():
            nonlocal hint_thread, hint_stop_event, hint_gen, toast_msg, toast_until
            if game_over or not valid_moves or hint_thread is not None:
                return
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
            toast_msg = "Đang tính nước đi gợi ý..."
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
                toast_msg = f"Đã lưu PGN: {filepath}"
            except OSError as ex:
                toast_msg = f"Lỗi lưu PGN: {ex}"
            toast_until = time.perf_counter() + 3.0

        # --------------------------------------------------------------
        # Main Game Loop
        # --------------------------------------------------------------
        while True:
            now = time.perf_counter()
            delta = now - last_tick
            last_tick = now

            if timed and not game_over:
                if gs.white_to_move:
                    white_time -= delta
                    if white_time <= 0:
                        white_time = 0.0
                        game_over = True
                        result_text = "BLACK WIN - WHITE TIME OUT"
                        pgn_result = "0-1"
                        cancel_workers()
                        self.sound.play("game_over")
                else:
                    black_time -= delta
                    if black_time <= 0:
                        black_time = 0.0
                        game_over = True
                        result_text = "WHITE WIN - BLACK TIME OUT"
                        pgn_result = "1-0"
                        cancel_workers()
                        self.sound.play("game_over")

            # Check finished hint worker
            if hint_thread is not None and not hint_thread.is_alive():
                if hint_box.get("gen") == hint_gen:
                    res: SearchResult = hint_box.get("result")
                    if res and res.move is not None:
                        hint_move = res.move
                        toast_msg = f"Gợi ý: {res.move.uci()} ({res.score_cp / 100.0:+.2f})"
                        toast_until = time.perf_counter() + 3.0
                hint_thread = None

            # Check finished AI worker
            if ai_thread is not None and not ai_thread.is_alive():
                if ai_result_box.get("gen") == search_gen and not game_over:
                    res: SearchResult = ai_result_box.get("result")
                    ai_thread = None
                    ai_stop_event = None
                    if res and res.move is not None:
                        # Map move back to current valid_moves instance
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

            # Launch AI worker asynchronously if it's AI's turn
            if not game_over and not is_human_turn() and ai_thread is None and valid_moves:
                search_gen += 1
                my_gen = search_gen
                ai_stop_event = threading.Event()
                ai_result_box.clear()
                ai_start_ts = time.perf_counter()

                # Smart time cap in timed games so AI never flags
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

            # Single clean event processing pipeline (no duplicate mouse polling!)
            for e in p.event.get():
                if e.type == p.QUIT:
                    cancel_workers()
                    return "quit"

                if e.type == p.MOUSEWHEEL:
                    # Scroll move log
                    total_rows = (len(gs.move_log) + 1) // 2
                    max_scroll = max(0, total_rows - 8)
                    move_scroll = max(0, min(max_scroll, move_scroll + e.y))

                if e.type == p.KEYDOWN:
                    if e.key == p.K_ESCAPE:
                        if pending_promotion is not None:
                            pending_promotion = None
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
                    elif e.key == p.K_h and is_human_turn():
                        trigger_hint()
                    elif e.key == p.K_p:
                        do_export_pgn()
                    elif e.key == p.K_m:
                        on = self.sound.toggle()
                        toast_msg = "Âm thanh: BẬT" if on else "Âm thanh: TẮT"
                        toast_until = time.perf_counter() + 1.8
                    elif e.key == p.K_t:
                        self.theme_idx = (self.theme_idx + 1) % len(BOARD_THEMES)

                elif e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                    pos = e.pos

                    # Top small toggles
                    if sound_rect.collidepoint(pos):
                        self.sound.toggle()
                        continue
                    if theme_btn_rect.collidepoint(pos):
                        self.theme_idx = (self.theme_idx + 1) % len(BOARD_THEMES)
                        continue

                    # Panel action buttons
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

                    # Game over overlay buttons
                    if game_over:
                        if again_rect.collidepoint(pos):
                            cancel_workers()
                            return "restart"
                        if home_rect.collidepoint(pos):
                            cancel_workers()
                            return "menu"
                        continue

                    # Promotion choice modal
                    if pending_promotion is not None:
                        start_sq, end_sq, color = pending_promotion
                        promo_rects = get_promotion_rects(
                            BOARD_X, BOARD_Y, SQ_SIZE, color, end_sq[1], flipped
                        )
                        picked = None
                        for pt, r in promo_rects:
                            if r.collidepoint(pos):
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

                    # Board interaction (Click-to-Move + Drag start)
                    if is_human_turn():
                        sq = self.screen_to_board(pos[0], pos[1], flipped)
                        if sq is None:
                            sq_selected = None
                            continue
                        r, c = sq
                        piece = gs.board[r][c]
                        ally = "w" if gs.white_to_move else "b"

                        if sq_selected is not None and sq_selected != sq:
                            # Attempt move from selected square to clicked square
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

            # Record leaderboard once if human won vs AI
            if game_over and not result_saved and game_mode == "PVAI":
                human_won = (
                    (settings["side"] == "WHITE" and result_text.startswith("WHITE WIN"))
                    or (settings["side"] == "BLACK" and result_text.startswith("BLACK WIN"))
                )
                if human_won:
                    add_leaderboard_result(
                        engine.get_difficulty_name(),
                        settings["time_mode"],
                        time.perf_counter() - game_start,
                        settings["side"],
                    )
                result_saved = True

            # ----------------------------------------------------------
            # Render Frame
            # ----------------------------------------------------------
            self.screen.fill(BG)

            # Eval bar
            eval_rect = p.Rect(0, BOARD_Y, EVAL_BAR_WIDTH, BOARD_SIZE)
            draw_eval_bar(self.screen, eval_rect, eval_cp, flipped=flipped)

            # Captured pieces strips (top & bottom of board)
            cap_w, cap_b, mat_diff = compute_captured_and_material(gs.board)
            top_strip = p.Rect(BOARD_X, 0, BOARD_SIZE, BOARD_Y)
            bot_strip = p.Rect(BOARD_X, BOARD_Y + BOARD_SIZE, BOARD_SIZE, BOARD_Y)
            if not flipped:
                draw_captured_strip(self.screen, top_strip, "BLACK", cap_b, max(0, -mat_diff), self.mini_images)
                draw_captured_strip(self.screen, bot_strip, "WHITE", cap_w, max(0, mat_diff), self.mini_images)
            else:
                draw_captured_strip(self.screen, top_strip, "WHITE", cap_w, max(0, mat_diff), self.mini_images)
                draw_captured_strip(self.screen, bot_strip, "BLACK", cap_b, max(0, -mat_diff), self.mini_images)

            # Board, highlights, pieces, hint arrow
            self.draw_board(flipped)
            self.draw_highlights(gs, valid_moves, sq_selected, flipped)
            self.draw_pieces(gs.board, flipped, skip_sq=drag_origin if dragging else None)

            if hint_move is not None:
                sx, sy = self.board_to_screen(hint_move.start_row, hint_move.start_col, flipped)
                ex, ey = self.board_to_screen(hint_move.end_row, hint_move.end_col, flipped)
                draw_arrow(
                    self.screen,
                    (sx + SQ_SIZE // 2, sy + SQ_SIZE // 2),
                    (ex + SQ_SIZE // 2, ey + SQ_SIZE // 2),
                    HINT_COLOR,
                )

            if dragging and drag_piece is not None:
                img = self.images[drag_piece]
                self.screen.blit(img, (drag_pos[0] - SQ_SIZE // 2, drag_pos[1] - SQ_SIZE // 2))

            if pending_promotion is not None:
                _, end_sq, color = pending_promotion
                draw_promotion_modal(
                    self.screen, BOARD_X, BOARD_Y, SQ_SIZE, color, end_sq[1], flipped, self.images
                )

            # Right side panel
            ai_busy = ai_thread is not None
            live_think = (time.perf_counter() - ai_start_ts) if ai_busy else ai_thinking_sec
            self.draw_side_panel(
                gs=gs,
                settings=settings,
                engine=engine,
                white_time=white_time,
                black_time=black_time,
                timed=timed,
                ai_busy=ai_busy,
                ai_thinking=live_think,
                ai_nodes=ai_nodes,
                ai_depth=ai_depth,
                ai_last_move=ai_last_move,
                ai_from_book=ai_from_book,
                move_scroll=move_scroll,
            )

            # Panel buttons
            draw_button(self.screen, theme_btn_rect, BOARD_THEMES[self.theme_idx][0], font_size=11)
            draw_button(
                self.screen,
                sound_rect,
                "SFX:ON" if self.sound.enabled else "SFX:OFF",
                selected=self.sound.enabled,
                font_size=11,
            )
            draw_button(self.screen, flip_rect, "FLIP (F)", font_size=12)
            draw_button(
                self.screen,
                hint_rect,
                "HINT (H)",
                disabled=(game_over or not is_human_turn()),
                font_size=12,
            )
            draw_button(self.screen, pgn_rect, "PGN (P)", font_size=12)
            draw_button(self.screen, menu_rect, "MENU", font_size=12)
            draw_button(self.screen, restart_rect, "RESTART", font_size=12)
            draw_button(
                self.screen,
                undo_rect,
                "UNDO (Z)",
                disabled=(len(gs.move_log) == 0),
                font_size=12,
            )

            # Toast notification
            if toast_msg and time.perf_counter() < toast_until:
                toast_rect = p.Rect(BOARD_X + 90, BOARD_Y + 12, BOARD_SIZE - 180, 32)
                p.draw.rect(self.screen, p.Color("#202530"), toast_rect, border_radius=8)
                p.draw.rect(self.screen, ACCENT, toast_rect, 1, border_radius=8)
                draw_text(self.screen, toast_msg, 12, WHITE, center=toast_rect.center, bold=True)

            # Result overlay
            if game_over:
                self.draw_result_overlay(result_text, settings, engine, again_rect, home_rect)

            p.display.flip()
            self.clock.tick(MAX_FPS)

    # ------------------------------------------------------------------
    # Board & Panel Drawing
    # ------------------------------------------------------------------
    def draw_board(self, flipped: bool):
        _, light_col, dark_col, _ = BOARD_THEMES[self.theme_idx]
        for r in range(8):
            for c in range(8):
                sx, sy = self.board_to_screen(r, c, flipped)
                color = light_col if (r + c) % 2 == 0 else dark_col
                p.draw.rect(self.screen, color, p.Rect(sx, sy, SQ_SIZE, SQ_SIZE))

        # Rank & File coordinate labels
        for i in range(8):
            row = 7 - i if flipped else i
            col = 7 - i if flipped else i
            rank_txt = ROWS_TO_RANKS[row]
            file_txt = COLS_TO_FILES[col]
            rank_col = dark_col if (row + (7 if flipped else 0)) % 2 == 0 else light_col
            file_col = dark_col if ((0 if flipped else 7) + col) % 2 == 0 else light_col
            draw_text(
                self.screen, rank_txt, 11, rank_col,
                pos=(BOARD_X + 3, BOARD_Y + i * SQ_SIZE + 2), bold=True,
            )
            draw_text(
                self.screen, file_txt, 11, file_col,
                right_pos=(BOARD_X + (i + 1) * SQ_SIZE - 4, BOARD_Y + BOARD_SIZE - 16), bold=True,
            )

    def draw_highlights(self, gs: GameState, valid_moves: list, sq_selected, flipped: bool):
        _, _, _, last_col = BOARD_THEMES[self.theme_idx]
        surf = p.Surface((SQ_SIZE, SQ_SIZE), p.SRCALPHA)

        # Last move highlight
        if gs.move_log:
            last = gs.move_log[-1]
            surf.fill(last_col)
            self.screen.blit(surf, self.board_to_screen(last.start_row, last.start_col, flipped))
            self.screen.blit(surf, self.board_to_screen(last.end_row, last.end_col, flipped))

        # King in check highlight
        if gs.in_check:
            kr, kc = gs.white_king_pos if gs.white_to_move else gs.black_king_pos
            surf.fill((225, 55, 55, 150))
            self.screen.blit(surf, self.board_to_screen(kr, kc, flipped))

        # Selected square & legal destination dots/rings
        if sq_selected is not None:
            sr, sc = sq_selected
            if gs.board[sr][sc][0] == ("w" if gs.white_to_move else "b"):
                surf.fill((79, 140, 255, 115))
                self.screen.blit(surf, self.board_to_screen(sr, sc, flipped))

                seen_targets = set()
                for mv in valid_moves:
                    if mv.start_row == sr and mv.start_col == sc:
                        target = (mv.end_row, mv.end_col)
                        if target in seen_targets:
                            continue
                        seen_targets.add(target)
                        tx, ty = self.board_to_screen(mv.end_row, mv.end_col, flipped)
                        cx, cy = tx + SQ_SIZE // 2, ty + SQ_SIZE // 2
                        dot_surf = p.Surface((SQ_SIZE, SQ_SIZE), p.SRCALPHA)
                        if mv.is_capture:
                            p.draw.circle(
                                dot_surf,
                                (20, 25, 35, 95),
                                (SQ_SIZE // 2, SQ_SIZE // 2),
                                SQ_SIZE // 2 - 4,
                                6,
                            )
                        else:
                            p.draw.circle(
                                dot_surf,
                                (20, 25, 35, 85),
                                (SQ_SIZE // 2, SQ_SIZE // 2),
                                11,
                            )
                        self.screen.blit(dot_surf, (tx, ty))

    def draw_pieces(self, board, flipped: bool, skip_sq=None):
        for r in range(8):
            for c in range(8):
                if skip_sq is not None and (r, c) == skip_sq:
                    continue
                piece = board[r][c]
                if piece != EMPTY:
                    sx, sy = self.board_to_screen(r, c, flipped)
                    self.screen.blit(self.images[piece], (sx, sy))

    def animate_move(self, move, board, flipped: bool):
        sx0, sy0 = self.board_to_screen(move.start_row, move.start_col, flipped)
        sx1, sy1 = self.board_to_screen(move.end_row, move.end_col, flipped)
        frames = 10
        _, light_col, dark_col, _ = BOARD_THEMES[self.theme_idx]

        for frame in range(1, frames + 1):
            t = frame / frames
            cur_x = sx0 + (sx1 - sx0) * t
            cur_y = sy0 + (sy1 - sy0) * t

            self.draw_board(flipped)
            self.draw_pieces(board, flipped, skip_sq=(move.end_row, move.end_col))

            # Redraw captured piece temporarily beneath moving piece until arrival
            if move.piece_captured != EMPTY:
                if move.is_en_passant:
                    cap_x, cap_y = self.board_to_screen(move.start_row, move.end_col, flipped)
                    self.screen.blit(self.images[move.piece_captured], (cap_x, cap_y))
                else:
                    sq_col = light_col if (move.end_row + move.end_col) % 2 == 0 else dark_col
                    p.draw.rect(self.screen, sq_col, p.Rect(sx1, sy1, SQ_SIZE, SQ_SIZE))
                    self.screen.blit(self.images[move.piece_captured], (sx1, sy1))

            self.screen.blit(self.images[move.piece_moved], (cur_x, cur_y))
            p.display.flip()
            self.clock.tick(120)

    def draw_side_panel(
        self,
        gs: GameState,
        settings: dict,
        engine: SearchEngine,
        white_time: float,
        black_time: float,
        timed: bool,
        ai_busy: bool,
        ai_thinking: float,
        ai_nodes: int,
        ai_depth: int,
        ai_last_move: str,
        ai_from_book: bool,
        move_scroll: int,
    ):
        panel_x = BOARD_X + BOARD_SIZE
        p.draw.rect(self.screen, PANEL, p.Rect(panel_x, 0, PANEL_WIDTH, SCREEN_HEIGHT))
        p.draw.line(self.screen, BORDER, (panel_x, 0), (panel_x, SCREEN_HEIGHT), 1)

        x = panel_x + 18
        draw_text(self.screen, "CHESS AI", 22, WHITE, pos=(x, 12), bold=True)

        mode_map = {"PVAI": "Người vs AI", "PVP": "Người vs Người", "AIVAI": "AI vs AI"}
        mode_lbl = mode_map.get(settings["game_mode"], "")
        if settings["game_mode"] != "PVP":
            subtitle = f"{mode_lbl}  •  {engine.get_difficulty_name()} (D{engine.get_difficulty_depth()})"
        else:
            subtitle = mode_lbl
        draw_text(self.screen, subtitle, 13, ACCENT, pos=(x, 48), bold=True)

        turn_str = "Lượt: TRẮNG" if gs.white_to_move else "Lượt: ĐEN"
        if gs.in_check:
            turn_str += "  (CHIẾU!)"
        draw_text(
            self.screen, turn_str, 13, DANGER if gs.in_check else MUTED, pos=(x, 70), bold=gs.in_check
        )

        # Clocks box
        timer_box = p.Rect(x, 98, PANEL_WIDTH - 36, 72)
        p.draw.rect(self.screen, CARD, timer_box, border_radius=8)
        p.draw.rect(self.screen, BORDER, timer_box, 1, border_radius=8)

        if timed:
            w_active = gs.white_to_move
            b_active = not gs.white_to_move
            draw_text(self.screen, "TRẮNG", 11, ACCENT if w_active else MUTED, pos=(x + 14, 108), bold=True)
            draw_text(
                self.screen, format_clock(white_time), 24,
                DANGER if white_time < 30 else WHITE, pos=(x + 14, 127), bold=True,
            )
            draw_text(self.screen, "ĐEN", 11, ACCENT if b_active else MUTED, pos=(x + 168, 108), bold=True)
            draw_text(
                self.screen, format_clock(black_time), 24,
                DANGER if black_time < 30 else WHITE, pos=(x + 168, 127), bold=True,
            )
        else:
            draw_text(
                self.screen, "THỜI GIAN: KHÔNG GIỚI HẠN", 13, WHITE,
                center=timer_box.center, bold=True,
            )

        # AI Telemetry Card
        ai_card = p.Rect(x, 182, PANEL_WIDTH - 36, 100)
        p.draw.rect(self.screen, CARD, ai_card, border_radius=8)
        p.draw.rect(self.screen, BORDER, ai_card, 1, border_radius=8)

        if ai_busy:
            dots = "." * (int(time.perf_counter() * 3) % 4)
            draw_text(self.screen, f"AI đang suy nghĩ{dots}", 14, GOLD, pos=(x + 12, 192), bold=True)
            draw_text(self.screen, f"Thời gian: {ai_thinking:.1f}s", 12, MUTED, pos=(x + 12, 218))
        else:
            draw_text(self.screen, "Thông số AI", 14, WHITE, pos=(x + 12, 190), bold=True)
            book_tag = " (Book)" if ai_from_book else f" (D{ai_depth})" if ai_depth else ""
            draw_text(self.screen, f"Nước vừa đi: {ai_last_move}{book_tag}", 12, MUTED, pos=(x + 12, 214))
            draw_text(self.screen, f"Suy nghĩ: {ai_thinking:.3f}s", 12, MUTED, pos=(x + 12, 234))
            nps = int(ai_nodes / ai_thinking) if ai_thinking > 0.001 else 0
            draw_text(self.screen, f"Nodes: {ai_nodes:,}  ({nps:,} n/s)", 12, MUTED, pos=(x + 12, 254))

        # Scrollable Move Log (SAN)
        draw_text(self.screen, "Lịch sử nước đi (cuộn chuột)", 13, WHITE, pos=(x, 294), bold=True)
        log_box = p.Rect(x, 318, PANEL_WIDTH - 36, 200)
        p.draw.rect(self.screen, CARD, log_box, border_radius=8)
        p.draw.rect(self.screen, BORDER, log_box, 1, border_radius=8)

        moves_text = gs.san_log if len(gs.san_log) == len(gs.move_log) else [str(m) for m in gs.move_log]
        rows = []
        for i in range(0, len(moves_text), 2):
            w_m = moves_text[i]
            b_m = moves_text[i + 1] if i + 1 < len(moves_text) else ""
            rows.append((i // 2 + 1, w_m, b_m))

        max_visible = 8
        end_idx = max(0, len(rows) - move_scroll)
        start_idx = max(0, end_idx - max_visible)
        visible_rows = rows[start_idx:end_idx]

        y = 326
        for m_num, w_m, b_m in visible_rows:
            draw_text(self.screen, f"{m_num}.", 13, MUTED, pos=(x + 12, y))
            draw_text(self.screen, w_m, 13, WHITE, pos=(x + 54, y))
            draw_text(self.screen, b_m, 13, WHITE, pos=(x + 166, y))
            y += 23

    def draw_result_overlay(self, result_text, settings, engine, again_rect, home_rect):
        overlay = p.Surface((BOARD_SIZE, BOARD_SIZE), p.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (BOARD_X, BOARD_Y))

        cx = BOARD_X + BOARD_SIZE // 2
        cy = BOARD_Y + BOARD_SIZE // 2
        box = p.Rect(cx - 190, cy - 115, 380, 230)
        p.draw.rect(self.screen, p.Color("#1f2430"), box, border_radius=14)
        p.draw.rect(self.screen, ACCENT, box, 2, border_radius=14)

        if result_text.startswith("DRAW"):
            title = "HÒA CỜ!"
            color = GOLD
        elif settings["game_mode"] == "PVAI":
            human_won = (
                (settings["side"] == "WHITE" and result_text.startswith("WHITE WIN"))
                or (settings["side"] == "BLACK" and result_text.startswith("BLACK WIN"))
            )
            title = "BẠN THẮNG!" if human_won else "BẠN THUA!"
            color = SUCCESS if human_won else DANGER
        else:
            title = "TRẮNG THẮNG!" if result_text.startswith("WHITE WIN") else "ĐEN THẮNG!"
            color = SUCCESS

        draw_text(self.screen, title, 30, color, center=(cx, cy - 68), bold=True)
        draw_text(self.screen, result_text, 13, WHITE, center=(cx, cy - 26), bold=True)
        if settings["game_mode"] != "PVP":
            draw_text(
                self.screen,
                f"AI: {engine.get_difficulty_name()} (Depth {engine.get_difficulty_depth()})",
                12,
                MUTED,
                center=(cx, cy + 4),
            )

        draw_button(self.screen, again_rect, "Chơi lại", selected=True, font_size=15)
        draw_button(self.screen, home_rect, "MENU", font_size=15)
