"""FIDE Perft move-generation and incremental Zobrist hashing verification tests."""

import pytest

from chess_engine import STARTING_FEN, load_fen


def perft(gs, depth: int) -> int:
    if depth == 0:
        return 1
    moves = gs.get_valid_moves()
    if depth == 1:
        return len(moves)
    total = 0
    for move in moves:
        gs.make_move(move)
        total += perft(gs, depth - 1)
        gs.undo_move()
    return total


@pytest.mark.parametrize(
    "name,fen,depth,expected",
    [
        ("startpos_d1", STARTING_FEN, 1, 20),
        ("startpos_d2", STARTING_FEN, 2, 400),
        ("startpos_d3", STARTING_FEN, 3, 8902),
        ("startpos_d4", STARTING_FEN, 4, 197281),
        (
            "kiwipete_d1",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            1,
            48,
        ),
        (
            "kiwipete_d2",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            2,
            2039,
        ),
        (
            "kiwipete_d3",
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
            3,
            97862,
        ),
        ("pos3_ep_pin_d3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 3, 2812),
        (
            "pos4_promotions_d3",
            "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
            3,
            9467,
        ),
        (
            "pos5_complex_d3",
            "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
            3,
            62379,
        ),
    ],
)
def test_perft_and_zobrist(name, fen, depth, expected):
    gs = load_fen(fen)
    orig_hash = gs.zobrist_hash
    nodes = perft(gs, depth)
    assert nodes == expected, f"{name}: got {nodes}, expected {expected}"
    assert gs.zobrist_hash == orig_hash
    assert gs.zobrist_hash == gs.compute_zobrist_hash()
