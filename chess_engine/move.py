"""Chess move representation supporting full promotion, en passant, castling, and UCI."""

from chess_engine.constants import (
    COLS_TO_FILES,
    EMPTY,
    FILES_TO_COLS,
    PROMOTION_TO_ID,
    RANKS_TO_ROWS,
    ROWS_TO_RANKS,
)


class Move:
    """Lightweight chess move object optimized for high-speed search trees."""

    __slots__ = (
        "start_row",
        "start_col",
        "end_row",
        "end_col",
        "piece_moved",
        "piece_captured",
        "is_pawn_promotion",
        "promotion_piece",
        "is_en_passant",
        "is_castle",
        "is_capture",
        "move_id",
        "san",
    )

    ranks_to_rows = RANKS_TO_ROWS
    rows_to_ranks = ROWS_TO_RANKS
    files_to_cols = FILES_TO_COLS
    cols_to_files = COLS_TO_FILES

    def __init__(
        self,
        start_sq,
        end_sq,
        board,
        is_en_passant=False,
        is_castle=False,
        promotion_piece="",
    ):
        self.start_row = start_sq[0]
        self.start_col = start_sq[1]
        self.end_row = end_sq[0]
        self.end_col = end_sq[1]

        self.piece_moved = board[self.start_row][self.start_col]
        self.piece_captured = board[self.end_row][self.end_col]

        self.is_pawn_promotion = (
            (self.piece_moved == "wp" and self.end_row == 0)
            or (self.piece_moved == "bp" and self.end_row == 7)
        )
        if self.is_pawn_promotion:
            self.promotion_piece = promotion_piece.upper() if promotion_piece else "Q"
        else:
            self.promotion_piece = ""

        self.is_en_passant = is_en_passant
        if self.is_en_passant:
            self.piece_captured = "wp" if self.piece_moved == "bp" else "bp"

        self.is_castle = is_castle
        self.is_capture = self.piece_captured != EMPTY

        promo_id = PROMOTION_TO_ID.get(self.promotion_piece, 0)
        self.move_id = (
            self.start_col * 10000
            + self.start_row * 1000
            + self.end_col * 100
            + self.end_row * 10
            + promo_id
        )
        self.san = ""

    def __eq__(self, other):
        if isinstance(other, Move):
            return self.move_id == other.move_id
        return False

    def __hash__(self):
        return self.move_id

    @staticmethod
    def get_file_rank(row, col):
        return COLS_TO_FILES[col] + ROWS_TO_RANKS[row]

    def uci(self):
        """Return UCI notation such as 'e2e4', 'e7e8q', 'e1g1'."""
        base = self.get_file_rank(self.start_row, self.start_col) + self.get_file_rank(
            self.end_row, self.end_col
        )
        if self.is_pawn_promotion:
            return base + self.promotion_piece.lower()
        return base

    def get_chess_notation(self):
        """Alias for UCI move notation."""
        return self.uci()

    def __str__(self):
        if self.san:
            return self.san
        if self.is_castle:
            return "O-O" if self.end_col == 6 else "O-O-O"
        end_square = self.get_file_rank(self.end_row, self.end_col)
        if self.piece_moved[1] == "p":
            text = (
                f"{COLS_TO_FILES[self.start_col]}x{end_square}"
                if self.is_capture
                else end_square
            )
            if self.is_pawn_promotion:
                text += f"={self.promotion_piece}"
            return text
        move_str = self.piece_moved[1]
        if self.is_capture:
            move_str += "x"
        return move_str + end_square

    def __repr__(self):
        return f"Move({self.uci()})"
