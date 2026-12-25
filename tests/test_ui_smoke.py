"""Headless Pygame UI smoke tests verifying rendering, board flipping, widgets, and audio safety."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as p

from ai.search import SearchEngine
from chess_engine import GameState
from ui.app import ChessApp
from ui.theme import BOARD_SIZE, BOARD_X, BOARD_Y, EVAL_BAR_WIDTH, SQ_SIZE
from ui.widgets import draw_eval_bar, draw_promotion_modal


def test_headless_ui_rendering_and_coordinates():
    app = ChessApp()
    app.init_pygame()
    try:
        assert len(app.images) == 12
        assert len(app.mini_images) == 12

        # Coordinate round-trip both normal and flipped
        for flipped in (False, True):
            for r in (0, 3, 7):
                for c in (0, 4, 7):
                    px, py = app.board_to_screen(r, c, flipped)
                    sq = app.screen_to_board(px + 10, py + 10, flipped)
                    assert sq == (r, c)

        gs = GameState()
        valid = gs.get_valid_moves()
        engine = SearchEngine(difficulty=2)
        settings = {
            "game_mode": "PVAI",
            "difficulty": 2,
            "time_mode": "5 MIN",
            "base_seconds": 300.0,
            "increment": 0.0,
            "side": "WHITE",
        }

        for flipped in (False, True):
            app.draw_board(flipped)
            app.draw_highlights(gs, valid, (6, 4), flipped)
            app.draw_pieces(gs.board, flipped)
            draw_eval_bar(
                app.screen,
                p.Rect(0, BOARD_Y, EVAL_BAR_WIDTH, BOARD_SIZE),
                score_cp=125,
                flipped=flipped,
            )
            draw_promotion_modal(
                app.screen, BOARD_X, BOARD_Y, SQ_SIZE, "w", 4, flipped, app.images
            )

        app.draw_side_panel(
            gs=gs,
            settings=settings,
            engine=engine,
            white_time=295.0,
            black_time=288.0,
            timed=True,
            ai_busy=False,
            ai_thinking=0.412,
            ai_nodes=5432,
            ai_depth=3,
            ai_last_move="e7e5",
            ai_from_book=False,
            move_scroll=0,
        )
        app.draw_result_overlay(
            "WHITE WIN - CHECKMATE",
            settings,
            engine,
            p.Rect(200, 300, 120, 40),
            p.Rect(340, 300, 120, 40),
        )
        app.sound.play("move")
    finally:
        p.quit()
