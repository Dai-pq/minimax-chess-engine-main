"""FEN parser/serializer and PGN exporter for GameState."""

from datetime import date

from chess_engine.board import GameState
from chess_engine.constants import (
    CASTLE_BKS,
    CASTLE_BQS,
    CASTLE_WKS,
    CASTLE_WQS,
    COLS_TO_FILES,
    EMPTY,
    FILES_TO_COLS,
    RANKS_TO_ROWS,
    ROWS_TO_RANKS,
)

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

_FEN_TO_PIECE = {
    "p": "bp", "r": "bR", "n": "bN", "b": "bB", "q": "bQ", "k": "bK",
    "P": "wp", "R": "wR", "N": "wN", "B": "wB", "Q": "wQ", "K": "wK",
}
_PIECE_TO_FEN = {v: k for k, v in _FEN_TO_PIECE.items()}


def load_fen(fen: str) -> GameState:
    """Create a GameState initialized from a standard FEN string."""
    parts = fen.strip().split()
    if len(parts) < 4:
        raise ValueError(f"Invalid FEN string: {fen!r}")

    gs = GameState()
    rows = parts[0].split("/")
    if len(rows) != 8:
        raise ValueError(f"FEN must have 8 ranks: {fen!r}")

    board = []
    white_king = None
    black_king = None

    for r_idx, rank_str in enumerate(rows):
        b_row = []
        c_idx = 0
        for ch in rank_str:
            if ch.isdigit():
                for _ in range(int(ch)):
                    b_row.append(EMPTY)
                    c_idx += 1
            elif ch in _FEN_TO_PIECE:
                piece = _FEN_TO_PIECE[ch]
                b_row.append(piece)
                if piece == "wK":
                    white_king = (r_idx, c_idx)
                elif piece == "bK":
                    black_king = (r_idx, c_idx)
                c_idx += 1
            else:
                raise ValueError(f"Unknown FEN piece {ch!r}")
        if len(b_row) != 8:
            raise ValueError(f"Invalid rank width in FEN: {rank_str!r}")
        board.append(b_row)

    if white_king is None or black_king is None:
        raise ValueError("FEN must contain both white and black kings")

    gs.board = board
    gs.white_king_pos = white_king
    gs.black_king_pos = black_king
    gs.white_to_move = parts[1] == "w"

    castling_str = parts[2]
    mask = 0
    if "K" in castling_str:
        mask |= CASTLE_WKS
    if "Q" in castling_str:
        mask |= CASTLE_WQS
    if "k" in castling_str:
        mask |= CASTLE_BKS
    if "q" in castling_str:
        mask |= CASTLE_BQS
    gs.castling_mask = mask
    gs._castle_mask_log = [mask]

    ep_str = parts[3]
    if ep_str != "-":
        col = FILES_TO_COLS[ep_str[0]]
        row = RANKS_TO_ROWS[ep_str[1]]
        gs.en_passant_possible = (row, col)
    else:
        gs.en_passant_possible = ()
    gs._ep_log = [gs.en_passant_possible]

    gs.halfmove_clock = int(parts[4]) if len(parts) > 4 else 0
    gs._halfmove_log = [gs.halfmove_clock]
    gs.fullmove_number = int(parts[5]) if len(parts) > 5 else 1

    gs.move_log = []
    gs.san_log = []
    gs.checkmate = False
    gs.stalemate = False
    gs.draw_reason = ""

    gs.zobrist_hash = gs.compute_zobrist_hash()
    gs._hash_log = [gs.zobrist_hash]
    gs.position_counts = {gs.zobrist_hash: 1}
    gs.in_check, gs.pins, gs.checks = gs.check_for_pins_and_checks()
    return gs


def to_fen(gs: GameState) -> str:
    """Serialize a GameState to a standard FEN string."""
    rank_strs = []
    for r in range(8):
        empty_run = 0
        out = []
        for c in range(8):
            piece = gs.board[r][c]
            if piece == EMPTY:
                empty_run += 1
            else:
                if empty_run:
                    out.append(str(empty_run))
                    empty_run = 0
                out.append(_PIECE_TO_FEN[piece])
        if empty_run:
            out.append(str(empty_run))
        rank_strs.append("".join(out))

    side = "w" if gs.white_to_move else "b"
    castling = repr(gs.current_castling_rights)
    if gs.en_passant_possible:
        ep = COLS_TO_FILES[gs.en_passant_possible[1]] + ROWS_TO_RANKS[gs.en_passant_possible[0]]
    else:
        ep = "-"
    return f"{'/'.join(rank_strs)} {side} {castling} {ep} {gs.halfmove_clock} {gs.fullmove_number}"


def export_pgn(
    gs: GameState,
    white_name="Player",
    black_name="Chess AI",
    result="*",
    event="Casual Game",
) -> str:
    """Export the game history as standard PGN text."""
    headers = [
        f'[Event "{event}"]',
        '[Site "Local"]',
        f'[Date "{date.today().strftime("%Y.%m.%d")}"]',
        f'[White "{white_name}"]',
        f'[Black "{black_name}"]',
        f'[Result "{result}"]',
    ]
    tokens = []
    moves_text = gs.san_log if len(gs.san_log) == len(gs.move_log) else [str(m) for m in gs.move_log]
    for idx in range(0, len(moves_text), 2):
        move_num = idx // 2 + 1
        if idx + 1 < len(moves_text):
            tokens.append(f"{move_num}. {moves_text[idx]} {moves_text[idx + 1]}")
        else:
            tokens.append(f"{move_num}. {moves_text[idx]}")
    tokens.append(result)
    return "\n".join(headers) + "\n\n" + " ".join(tokens) + "\n"
