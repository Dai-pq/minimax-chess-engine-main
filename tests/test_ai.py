"""Tests for AI tactical accuracy, mate distance preference, opening book, and speed."""

import threading

from ai import SearchEngine, evaluate_board
from ai.search import MATE_THRESHOLD
from chess_engine import GameState, load_fen


def test_ai_finds_mate_in_1():
    gs = load_fen("6k1/5ppp/8/8/8/8/8/3R2K1 w - - 0 1")
    engine = SearchEngine(difficulty=2)
    res = engine.find_best_move(gs, use_book=False)
    assert res.move is not None
    assert res.move.uci() == "d1d8"
    assert res.score_cp >= MATE_THRESHOLD


def test_ai_prefers_mate_in_1_over_mate_in_2():
    # White K on g6, Q on b1, Black K on h8 -> Qb8# is immediate Mate-in-1
    gs = load_fen("7k/8/6K1/8/8/8/8/1Q6 w - - 0 1")
    engine = SearchEngine(difficulty=3)
    for _ in range(5):
        engine.clear_tables()
        res = engine.find_best_move(gs, max_depth=3, time_limit=2.0, use_book=False)
        assert res.move is not None
        assert res.move.uci() == "b1b8"


def test_ai_finds_mate_in_2_sacrifice():
    # 1. Qxe8+ Rxe8 2. Rxe8#
    gs = load_fen("4r1k1/5ppp/8/8/8/8/4QPPP/4R1K1 w - - 0 1")
    engine = SearchEngine(difficulty=3)
    res = engine.find_best_move(gs, max_depth=4, time_limit=3.0, use_book=False)
    assert res.move is not None
    assert res.move.uci() == "e2e8"
    assert res.score_cp >= MATE_THRESHOLD


def test_ai_captures_hanging_queen():
    gs = load_fen("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1")
    engine = SearchEngine(difficulty=2)
    res = engine.find_best_move(gs, use_book=False)
    assert res.move is not None
    assert res.move.uci() == "d1d5"


def test_ai_never_returns_none_when_forced_mated():
    # Black has only Kh8-g8 before getting mated
    gs = load_fen("7k/1Q6/5K2/8/8/8/8/8 b - - 0 1")
    engine = SearchEngine(difficulty=3)
    res = engine.find_best_move(gs, max_depth=3, time_limit=2.0, use_book=False)
    assert res.move is not None
    assert res.move.uci() == "h8g8"


def test_opening_book_returns_instant_move():
    gs = GameState()
    engine = SearchEngine(difficulty=3)
    res = engine.find_best_move(gs, use_book=True)
    assert res.move is not None
    assert res.from_book is True
    assert res.elapsed < 0.05


def test_evaluation_is_symmetric_for_starting_position():
    gs = GameState()
    assert evaluate_board(gs) == 0


def test_search_respects_stop_event():
    gs = load_fen("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQK2R w KQkq - 4 5")
    engine = SearchEngine(difficulty=4)
    stop_ev = threading.Event()
    stop_ev.set()
    res = engine.find_best_move(gs, use_book=False, stop_event=stop_ev)
    assert res.move is not None
    assert res.elapsed < 0.5


def test_midgame_depth_4_speed_within_budget():
    gs = load_fen("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQK2R w KQkq - 4 5")
    engine = SearchEngine(difficulty=3)
    res = engine.find_best_move(gs, max_depth=4, time_limit=3.0, use_book=False)
    assert res.move is not None
    assert res.depth >= 4
    assert res.elapsed < 3.0
