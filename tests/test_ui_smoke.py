"""Headless Pygame UI v3.0 smoke tests covering all screens, widgets, icons, and opening names."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as p

from ai.opening_book import OPENING_BOOK
from ai.search import SearchEngine
from chess_engine import GameState
from ui.app import ChessApp
from ui.theme import BOARD_SIZE, BOARD_X, BOARD_Y, EVAL_BAR_WIDTH, EVAL_X, PLAYER_BAR_HEIGHT, OUTER_PAD
from ui.widgets import draw_eval_bar, draw_player_bar, draw_promotion_modal


def test_headless_ui_v3_all_screens_and_widgets():
    app = ChessApp()
    app.init_pygame()
    try:
        assert len(app.images) == 12
        assert len(app.drag_images) == 12
        assert len(app.mini_images) == 12

        # Coordinate round-trip both normal and flipped
        for flipped in (False, True):
            for r in (0, 3, 7):
                for c in (0, 4, 7):
                    px, py = app.board_to_screen(r, c, flipped)
                    sq = app.screen_to_board(px + 10, py + 10, flipped)
                    assert sq == (r, c)

        # Render all menu/secondary screens cleanly
        app.draw_main_menu_frame()
        app.draw_setup_frame("PVAI", 3, 1, "WHITE")
        app.draw_leaderboard_frame(
            "ALL",
            False,
            entries=[{"difficulty": "HARD", "mode": "5 MIN", "side": "Trắng", "time": 124.5}],
        )
        app.draw_guide_frame()

        # Gameplay & opening name detection
        gs = GameState()
        valid = gs.get_valid_moves()
        for uci in ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5"):
            mv = next(m for m in valid if m.uci() == uci)
            valid = gs.make_move(mv, record_san=True, valid_moves=valid)
        opening = OPENING_BOOK.get_opening_name(gs)
        assert "Italian" in opening

        engine = SearchEngine(difficulty=3)
        settings = {
            "game_mode": "PVAI",
            "difficulty": 3,
            "time_mode": "5 MIN",
            "base_seconds": 300.0,
            "increment": 0.0,
            "side": "WHITE",
        }

        for flipped in (False, True):
            app.draw_board(flipped)
            app.draw_highlights(
                board=gs.board,
                last_move=gs.move_log[-1],
                in_check=gs.in_check,
                king_pos=gs.white_king_pos,
                valid_moves=valid,
                sq_selected=(7, 3),
                white_to_move=gs.white_to_move,
                flipped=flipped,
            )
            app.draw_pieces(gs.board, flipped)
            draw_eval_bar(
                app.screen,
                p.Rect(EVAL_X, BOARD_Y, EVAL_BAR_WIDTH, BOARD_SIZE),
                display_ratio=0.58,
                score_cp=125,
                flipped=flipped,
            )
            draw_player_bar(
                app.screen,
                p.Rect(BOARD_X, OUTER_PAD, BOARD_SIZE, PLAYER_BAR_HEIGHT),
                name="AI • HARD",
                is_ai=True,
                is_white=False,
                is_active=False,
                captured_pieces=["wp", "wN"],
                advantage=0,
                mini_images=app.mini_images,
                clock_text="04:12",
            )
            draw_promotion_modal(app.screen, BOARD_X, BOARD_Y, BOARD_SIZE, "w", app.images)

        click_rects = app.draw_side_panel(
            gs=gs,
            settings=settings,
            engine=engine,
            game_over=False,
            result_subtitle="",
            opening_name=opening,
            ai_busy=False,
            ai_thinking=0.412,
            ai_nodes=5432,
            ai_depth=4,
            ai_last_move="f8c5",
            ai_from_book=True,
            move_scroll=0,
            view_ply=len(gs.move_log),
        )
        assert len(click_rects) == 6

        app.draw_result_overlay(
            winner_side="WHITE",
            title="Bạn thắng!",
            subtitle="Chiếu hết • Quân Trắng chiến thắng",
            settings=settings,
            engine=engine,
            total_moves=32,
            duration_sec=214.0,
            again_rect=p.Rect(160, 400, 114, 42),
            review_rect=p.Rect(282, 400, 118, 42),
            menu_rect=p.Rect(408, 400, 88, 42),
        )
        app.sound.play("move")
    finally:
        p.quit()
