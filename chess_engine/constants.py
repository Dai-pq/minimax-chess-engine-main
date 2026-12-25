"""Shared constants and deterministic Zobrist hash keys for the chess engine."""

import random

EMPTY = "--"

BOARD_SIZE = 8

# Castling bitmasks
CASTLE_WKS = 1  # White kingside (K)
CASTLE_WQS = 2  # White queenside (Q)
CASTLE_BKS = 4  # Black kingside (k)
CASTLE_BQS = 8  # Black queenside (q)
CASTLE_ALL = CASTLE_WKS | CASTLE_WQS | CASTLE_BKS | CASTLE_BQS

PROMOTION_PIECES = ("Q", "R", "B", "N")
PROMOTION_TO_ID = {"": 0, "Q": 1, "R": 2, "B": 3, "N": 4}

# Movement directions
STRAIGHT_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAGONAL_DIRS = ((-1, -1), (-1, 1), (1, 1), (1, -1))
ALL_DIRS = STRAIGHT_DIRS + DIAGONAL_DIRS
KNIGHT_DIRS = (
    (-2, -1), (-1, -2), (1, -2), (2, -1),
    (2, 1), (1, 2), (-1, 2), (-2, 1),
)

# Coordinate conversions
RANKS_TO_ROWS = {"1": 7, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 0}
ROWS_TO_RANKS = {v: k for k, v in RANKS_TO_ROWS.items()}
FILES_TO_COLS = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
COLS_TO_FILES = {v: k for k, v in FILES_TO_COLS.items()}

# Piece indexing for Zobrist hashing
PIECE_TO_INDEX = {
    "wp": 0, "wN": 1, "wB": 2, "wR": 3, "wQ": 4, "wK": 5,
    "bp": 6, "bN": 7, "bB": 8, "bR": 9, "bQ": 10, "bK": 11,
}

# Deterministic 64-bit Zobrist tables
_rng = random.Random(20260401)
ZOBRIST_PIECE = [
    [_rng.getrandbits(64) for _ in range(64)]
    for _ in range(12)
]
ZOBRIST_SIDE = _rng.getrandbits(64)
ZOBRIST_CASTLING = [_rng.getrandbits(64) for _ in range(16)]
ZOBRIST_EP_FILE = [_rng.getrandbits(64) for _ in range(9)]  # 0..7 = file a..h, 8 = none
