"""Unit tests for FIDE chess rules, special moves, draw conditions, FEN, SAN, and PGN."""

import copy

from chess_engine import STARTING_FEN, GameState, export_pgn, load_fen, to_fen


def _find_uci(valid_moves, uci_str):
    for m in valid_moves:
        if m.uci() == uci_str:
            return m
    return None


def test_queenside_castling_allowed_when_b1_attacked():
    # Black rook on b8 attacks b1; queenside castling MUST still be legal!
    gs = load_fen("1r2k3/8/8/8/8/8/8/R3K3 w Q - 0 1")
    moves = gs.get_valid_moves()
    castles = [m.uci() for m in moves if m.is_castle]
    assert "e1c1" in castles


def test_queenside_castling_blocked_when_d1_or_c1_attacked():
    gs_d1 = load_fen("3r2k1/8/8/8/8/8/8/R3K3 w Q - 0 1")
    assert not any(m.is_castle for m in gs_d1.get_valid_moves())

    gs_c1 = load_fen("2r3k1/8/8/8/8/8/8/R3K3 w Q - 0 1")
    assert not any(m.is_castle for m in gs_c1.get_valid_moves())


def test_en_passant_resolves_check_from_double_pushed_pawn():
    # Black pawn on d5 gives check to White king on e4; White pawn on e5 captures d6 e.p.
    gs = load_fen("4k3/8/8/3pP3/4K3/8/8/8 w - d6 0 1")
    moves = gs.get_valid_moves()
    assert _find_uci(moves, "e5d6") is not None


def test_en_passant_blocked_by_diagonal_pin():
    # White king b2, White pawn e5, Black bishop g7 (diagonal pin); e5xd6 e.p. is ILLEGAL!
    gs = load_fen("4k3/6b1/8/3pP3/8/8/1K6/8 w - d6 0 1")
    moves = gs.get_valid_moves()
    assert _find_uci(moves, "e5d6") is None


def test_en_passant_blocked_by_horizontal_pin():
    # White king a5, White pawn d5, Black pawn e5, Black rook h5 -> d5xe6 exposes king!
    gs = load_fen("4k3/8/8/K2pP2r/8/8/8/8 w - d6 0 1")
    moves = gs.get_valid_moves()
    assert _find_uci(moves, "e5d6") is None


def test_full_four_piece_promotion_and_undo():
    gs = load_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    orig_board = copy.deepcopy(gs.board)
    moves = gs.get_valid_moves()
    promos = sorted(m.promotion_piece for m in moves if m.is_pawn_promotion)
    assert promos == ["B", "N", "Q", "R"]

    knight_promo = _find_uci(moves, "a7a8n")
    assert knight_promo is not None
    gs.make_move(knight_promo)
    assert gs.board[0][0] == "wN"
    gs.undo_move()
    assert gs.board == orig_board


def test_checkmate_and_stalemate():
    # Fool's mate
    gs_mate = load_fen("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
    assert gs_mate.get_valid_moves() == []
    assert gs_mate.checkmate is True
    assert gs_mate.stalemate is False

    # Stalemate
    gs_stale = load_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    assert gs_stale.get_valid_moves() == []
    assert gs_stale.checkmate is False
    assert gs_stale.stalemate is True
    assert gs_stale.is_draw() is True
    assert gs_stale.draw_reason == "STALEMATE"


def test_threefold_repetition_draw():
    gs = GameState()
    sequence = ["g1f3", "g8f6", "f3g1", "f6g8", "g1f3", "g8f6", "f3g1", "f6g8"]
    for uci in sequence:
        mv = _find_uci(gs.get_valid_moves(), uci)
        assert mv is not None
        gs.make_move(mv)
    assert gs.is_threefold_repetition() is True
    assert gs.is_draw() is True
    assert gs.draw_reason == "THREEFOLD REPETITION"


def test_fifty_move_rule_draw():
    gs = load_fen("4k3/8/8/8/8/8/8/4K2R w - - 99 50")
    mv = _find_uci(gs.get_valid_moves(), "h1h2")
    gs.make_move(mv)
    assert gs.halfmove_clock == 100
    assert gs.is_fifty_move_draw() is True
    assert gs.is_draw() is True
    assert gs.draw_reason == "FIFTY-MOVE RULE"


def test_insufficient_material_draw():
    assert load_fen("4k3/8/8/8/8/8/8/4K3 w - - 0 1").is_insufficient_material() is True
    assert load_fen("4k3/8/8/8/8/8/8/4KB2 w - - 0 1").is_insufficient_material() is True
    assert load_fen("4k3/8/8/8/8/8/8/4KN2 w - - 0 1").is_insufficient_material() is True
    # Same-colored bishops (c1 dark, f8 dark -> both (r+c)%2 == 1)
    assert load_fen("4kb2/8/8/8/8/8/8/2B1K3 w - - 0 1").is_insufficient_material() is True
    # Opposite-colored bishops -> NOT insufficient
    assert load_fen("2b1k3/8/8/8/8/8/8/2B1K3 w - - 0 1").is_insufficient_material() is False
    # Rook vs King -> NOT insufficient
    assert load_fen("4k3/8/8/8/8/8/8/4K2R w - - 0 1").is_insufficient_material() is False


def test_fen_roundtrip_and_san_pgn():
    gs = load_fen(STARTING_FEN)
    assert to_fen(gs) == STARTING_FEN

    valid = gs.get_valid_moves()
    for uci in ["e2e4", "e7e5", "g1f3", "b8c6"]:
        mv = _find_uci(valid, uci)
        valid = gs.make_move(mv, record_san=True, valid_moves=valid)

    assert gs.san_log == ["e4", "e5", "Nf3", "Nc6"]
    pgn = export_pgn(gs, white_name="Alice", black_name="AI", result="*")
    assert "1. e4 e5 2. Nf3 Nc6 *" in pgn
