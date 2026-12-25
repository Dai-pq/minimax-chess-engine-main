"""FIDE-compliant Chess GameState with incremental Zobrist hashing and fast make/undo."""

from chess_engine.constants import (
    ALL_DIRS,
    CASTLE_ALL,
    CASTLE_BKS,
    CASTLE_BQS,
    CASTLE_WKS,
    CASTLE_WQS,
    COLS_TO_FILES,
    DIAGONAL_DIRS,
    EMPTY,
    KNIGHT_DIRS,
    PIECE_TO_INDEX,
    PROMOTION_PIECES,
    ROWS_TO_RANKS,
    STRAIGHT_DIRS,
    ZOBRIST_CASTLING,
    ZOBRIST_EP_FILE,
    ZOBRIST_PIECE,
    ZOBRIST_SIDE,
)
from chess_engine.move import Move


class CastlingRights:
    """View wrapper over the 4-bit castling rights mask."""

    __slots__ = ("wks", "wqs", "bks", "bqs")

    def __init__(self, wks=True, wqs=True, bks=True, bqs=True):
        self.wks = wks
        self.wqs = wqs
        self.bks = bks
        self.bqs = bqs

    @classmethod
    def from_mask(cls, mask):
        return cls(
            bool(mask & CASTLE_WKS),
            bool(mask & CASTLE_WQS),
            bool(mask & CASTLE_BKS),
            bool(mask & CASTLE_BQS),
        )

    def to_mask(self):
        mask = 0
        if self.wks:
            mask |= CASTLE_WKS
        if self.wqs:
            mask |= CASTLE_WQS
        if self.bks:
            mask |= CASTLE_BKS
        if self.bqs:
            mask |= CASTLE_BQS
        return mask

    def __eq__(self, other):
        if isinstance(other, CastlingRights):
            return self.to_mask() == other.to_mask()
        return False

    def __repr__(self):
        s = ""
        if self.wks:
            s += "K"
        if self.wqs:
            s += "Q"
        if self.bks:
            s += "k"
        if self.bqs:
            s += "q"
        return s or "-"


class GameState:
    """Complete chess board state, legal move generator, and FIDE draw detector."""

    def __init__(self):
        self.board = [
            ["bR", "bN", "bB", "bQ", "bK", "bB", "bN", "bR"],
            ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
            [EMPTY] * 8,
            [EMPTY] * 8,
            [EMPTY] * 8,
            [EMPTY] * 8,
            ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
            ["wR", "wN", "wB", "wQ", "wK", "wB", "wN", "wR"],
        ]
        self.move_functions = {
            "p": self.get_pawn_moves,
            "R": self.get_rook_moves,
            "N": self.get_knight_moves,
            "B": self.get_bishop_moves,
            "Q": self.get_queen_moves,
            "K": self.get_king_moves,
        }
        self.white_to_move = True
        self.move_log = []
        self.san_log = []

        self.white_king_pos = (7, 4)
        self.black_king_pos = (0, 4)

        self.in_check = False
        self.checkmate = False
        self.stalemate = False
        self.draw_reason = ""
        self.pins = []
        self.checks = []

        self.en_passant_possible = ()
        self._ep_log = [()]

        self.castling_mask = CASTLE_ALL
        self._castle_mask_log = [CASTLE_ALL]

        self.halfmove_clock = 0
        self._halfmove_log = [0]
        self.fullmove_number = 1

        self.zobrist_hash = self.compute_zobrist_hash()
        self._hash_log = [self.zobrist_hash]
        self.position_counts = {self.zobrist_hash: 1}

    @property
    def current_castling_rights(self):
        return CastlingRights.from_mask(self.castling_mask)

    def clone(self):
        """Return an independent lightweight copy of the current GameState."""
        copy_gs = GameState.__new__(GameState)
        copy_gs.board = [row[:] for row in self.board]
        copy_gs.move_functions = {
            "p": copy_gs.get_pawn_moves,
            "R": copy_gs.get_rook_moves,
            "N": copy_gs.get_knight_moves,
            "B": copy_gs.get_bishop_moves,
            "Q": copy_gs.get_queen_moves,
            "K": copy_gs.get_king_moves,
        }
        copy_gs.white_to_move = self.white_to_move
        copy_gs.move_log = self.move_log[:]
        copy_gs.san_log = self.san_log[:]
        copy_gs.white_king_pos = self.white_king_pos
        copy_gs.black_king_pos = self.black_king_pos
        copy_gs.in_check = self.in_check
        copy_gs.checkmate = self.checkmate
        copy_gs.stalemate = self.stalemate
        copy_gs.draw_reason = self.draw_reason
        copy_gs.pins = self.pins[:]
        copy_gs.checks = self.checks[:]
        copy_gs.en_passant_possible = self.en_passant_possible
        copy_gs._ep_log = self._ep_log[:]
        copy_gs.castling_mask = self.castling_mask
        copy_gs._castle_mask_log = self._castle_mask_log[:]
        copy_gs.halfmove_clock = self.halfmove_clock
        copy_gs._halfmove_log = self._halfmove_log[:]
        copy_gs.fullmove_number = self.fullmove_number
        copy_gs.zobrist_hash = self.zobrist_hash
        copy_gs._hash_log = self._hash_log[:]
        copy_gs.position_counts = self.position_counts.copy()
        return copy_gs

    def compute_zobrist_hash(self):
        """Compute full 64-bit Zobrist hash from scratch."""
        h = 0
        board = self.board
        for r in range(8):
            row = board[r]
            base = r * 8
            for c in range(8):
                piece = row[c]
                if piece != EMPTY:
                    h ^= ZOBRIST_PIECE[PIECE_TO_INDEX[piece]][base + c]
        if not self.white_to_move:
            h ^= ZOBRIST_SIDE
        h ^= ZOBRIST_CASTLING[self.castling_mask]
        ep_idx = self.en_passant_possible[1] if self.en_passant_possible else 8
        h ^= ZOBRIST_EP_FILE[ep_idx]
        return h

    def make_move(self, move, record_san=False, valid_moves=None):
        """Execute a legal move and incrementally update board, rights, and Zobrist hash."""
        san_text = ""
        if record_san:
            san_text = self._compute_san_prefix(move, valid_moves)

        h = self.zobrist_hash
        board = self.board
        sr, sc = move.start_row, move.start_col
        er, ec = move.end_row, move.end_col
        moved = move.piece_moved
        captured = move.piece_captured

        # Remove old ep & castling from hash
        old_ep_idx = self.en_passant_possible[1] if self.en_passant_possible else 8
        h ^= ZOBRIST_EP_FILE[old_ep_idx]
        h ^= ZOBRIST_CASTLING[self.castling_mask]

        # Remove moved piece from start square
        h ^= ZOBRIST_PIECE[PIECE_TO_INDEX[moved]][sr * 8 + sc]
        board[sr][sc] = EMPTY

        # Handle normal capture vs en passant capture
        if move.is_en_passant:
            board[sr][ec] = EMPTY
            h ^= ZOBRIST_PIECE[PIECE_TO_INDEX[captured]][sr * 8 + ec]
        elif captured != EMPTY:
            h ^= ZOBRIST_PIECE[PIECE_TO_INDEX[captured]][er * 8 + ec]

        # Place piece on destination square (with promotion if applicable)
        if move.is_pawn_promotion:
            final_piece = moved[0] + move.promotion_piece
        else:
            final_piece = moved
        board[er][ec] = final_piece
        h ^= ZOBRIST_PIECE[PIECE_TO_INDEX[final_piece]][er * 8 + ec]

        # Update king coordinates
        if moved == "wK":
            self.white_king_pos = (er, ec)
        elif moved == "bK":
            self.black_king_pos = (er, ec)

        # Execute castling rook transfer
        if move.is_castle:
            if ec - sc == 2:  # Kingside
                rook = board[er][ec + 1]
                board[er][ec - 1] = rook
                board[er][ec + 1] = EMPTY
                r_idx = PIECE_TO_INDEX[rook]
                h ^= ZOBRIST_PIECE[r_idx][er * 8 + (ec + 1)]
                h ^= ZOBRIST_PIECE[r_idx][er * 8 + (ec - 1)]
            else:  # Queenside
                rook = board[er][ec - 2]
                board[er][ec + 1] = rook
                board[er][ec - 2] = EMPTY
                r_idx = PIECE_TO_INDEX[rook]
                h ^= ZOBRIST_PIECE[r_idx][er * 8 + (ec - 2)]
                h ^= ZOBRIST_PIECE[r_idx][er * 8 + (ec + 1)]

        # Update en passant target square
        if moved[1] == "p" and abs(sr - er) == 2:
            self.en_passant_possible = ((sr + er) // 2, ec)
            h ^= ZOBRIST_EP_FILE[ec]
        else:
            self.en_passant_possible = ()
            h ^= ZOBRIST_EP_FILE[8]
        self._ep_log.append(self.en_passant_possible)

        # Update castling rights mask
        self._update_castling_mask(move)
        self._castle_mask_log.append(self.castling_mask)
        h ^= ZOBRIST_CASTLING[self.castling_mask]

        # Update clocks
        if moved[1] == "p" or move.is_capture:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1
        self._halfmove_log.append(self.halfmove_clock)

        if not self.white_to_move:
            self.fullmove_number += 1

        # Flip side to move
        self.white_to_move = not self.white_to_move
        h ^= ZOBRIST_SIDE

        self.zobrist_hash = h
        self._hash_log.append(h)
        self.position_counts[h] = self.position_counts.get(h, 0) + 1

        self.move_log.append(move)
        self.checkmate = False
        self.stalemate = False
        self.draw_reason = ""

        if record_san:
            next_moves = self.get_valid_moves()
            if self.checkmate:
                san_text += "#"
            elif self.in_check:
                san_text += "+"
            move.san = san_text
            self.san_log.append(san_text)
            return next_moves
        return None

    def undo_move(self):
        """Revert the last move in O(1) without deep copies."""
        if not self.move_log:
            return

        # Decrement current hash count
        cur_hash = self._hash_log.pop()
        cnt = self.position_counts.get(cur_hash, 1)
        if cnt <= 1:
            self.position_counts.pop(cur_hash, None)
        else:
            self.position_counts[cur_hash] = cnt - 1
        self.zobrist_hash = self._hash_log[-1]

        move = self.move_log.pop()
        if len(self.san_log) > len(self.move_log):
            self.san_log.pop()

        board = self.board
        sr, sc = move.start_row, move.start_col
        er, ec = move.end_row, move.end_col

        # Restore side & fullmove counter
        self.white_to_move = not self.white_to_move
        if not self.white_to_move:
            self.fullmove_number -= 1

        board[sr][sc] = move.piece_moved
        if move.is_en_passant:
            board[er][ec] = EMPTY
            board[sr][ec] = move.piece_captured
        else:
            board[er][ec] = move.piece_captured

        if move.piece_moved == "wK":
            self.white_king_pos = (sr, sc)
        elif move.piece_moved == "bK":
            self.black_king_pos = (sr, sc)

        if move.is_castle:
            if ec - sc == 2:
                board[er][ec + 1] = board[er][ec - 1]
                board[er][ec - 1] = EMPTY
            else:
                board[er][ec - 2] = board[er][ec + 1]
                board[er][ec + 1] = EMPTY

        self._ep_log.pop()
        self.en_passant_possible = self._ep_log[-1]

        self._castle_mask_log.pop()
        self.castling_mask = self._castle_mask_log[-1]

        self._halfmove_log.pop()
        self.halfmove_clock = self._halfmove_log[-1]

        self.checkmate = False
        self.stalemate = False
        self.draw_reason = ""

    def _update_castling_mask(self, move):
        mask = self.castling_mask
        if not mask:
            return
        moved = move.piece_moved
        sr, sc = move.start_row, move.start_col
        er, ec = move.end_row, move.end_col

        if moved == "wK":
            mask &= ~(CASTLE_WKS | CASTLE_WQS)
        elif moved == "bK":
            mask &= ~(CASTLE_BKS | CASTLE_BQS)
        elif moved == "wR":
            if sr == 7:
                if sc == 0:
                    mask &= ~CASTLE_WQS
                elif sc == 7:
                    mask &= ~CASTLE_WKS
        elif moved == "bR":
            if sr == 0:
                if sc == 0:
                    mask &= ~CASTLE_BQS
                elif sc == 7:
                    mask &= ~CASTLE_BKS

        captured = move.piece_captured
        if captured == "wR" and er == 7:
            if ec == 0:
                mask &= ~CASTLE_WQS
            elif ec == 7:
                mask &= ~CASTLE_WKS
        elif captured == "bR" and er == 0:
            if ec == 0:
                mask &= ~CASTLE_BQS
            elif ec == 7:
                mask &= ~CASTLE_BKS

        self.castling_mask = mask

    # ------------------------------------------------------------------
    # Draw Conditions (FIDE Rules)
    # ------------------------------------------------------------------
    def is_threefold_repetition(self):
        return self.position_counts.get(self.zobrist_hash, 0) >= 3

    def is_fifty_move_draw(self):
        return self.halfmove_clock >= 100

    def is_insufficient_material(self):
        """Return True if neither side has sufficient mating material (FIDE)."""
        minor_pieces = []
        board = self.board
        for r in range(8):
            row = board[r]
            for c in range(8):
                piece = row[c]
                if piece == EMPTY or piece[1] == "K":
                    continue
                pt = piece[1]
                if pt in ("p", "R", "Q"):
                    return False
                minor_pieces.append((piece[0], pt, (r + c) & 1))
                if len(minor_pieces) > 2:
                    return False

        if len(minor_pieces) <= 1:
            # K vs K, K+B vs K, K+N vs K
            return True
        # Two minor pieces total: insufficient only if both are bishops on same color square
        if minor_pieces[0][1] == "B" and minor_pieces[1][1] == "B":
            if minor_pieces[0][2] == minor_pieces[1][2]:
                return True
        return False

    def is_draw(self):
        if self.stalemate:
            self.draw_reason = "STALEMATE"
            return True
        if self.is_threefold_repetition():
            self.draw_reason = "THREEFOLD REPETITION"
            return True
        if self.is_fifty_move_draw():
            self.draw_reason = "FIFTY-MOVE RULE"
            return True
        if self.is_insufficient_material():
            self.draw_reason = "INSUFFICIENT MATERIAL"
            return True
        return False

    # ------------------------------------------------------------------
    # Legal Move Generation (FIDE 100% Perft-verified)
    # ------------------------------------------------------------------
    def get_valid_moves(self):
        """Generate all strictly legal moves for the side to move."""
        self.checkmate = False
        self.stalemate = False
        self.draw_reason = ""

        moves = []
        self.in_check, self.pins, self.checks = self.check_for_pins_and_checks()
        king_row, king_col = (
            self.white_king_pos if self.white_to_move else self.black_king_pos
        )

        if self.in_check:
            if len(self.checks) == 1:
                all_moves = self.get_all_possible_moves()
                check = self.checks[0]
                check_row, check_col, d_row, d_col = check
                piece_checking = self.board[check_row][check_col]

                if piece_checking[1] == "N":
                    valid_squares = {(check_row, check_col)}
                else:
                    valid_squares = set()
                    for i in range(1, 8):
                        sq = (king_row + d_row * i, king_col + d_col * i)
                        valid_squares.add(sq)
                        if sq[0] == check_row and sq[1] == check_col:
                            break

                for mv in all_moves:
                    if mv.piece_moved[1] == "K":
                        moves.append(mv)
                    elif (mv.end_row, mv.end_col) in valid_squares:
                        moves.append(mv)
                    elif mv.is_en_passant and (mv.start_row, mv.end_col) == (
                        check_row,
                        check_col,
                    ):
                        # En passant captures the double-pushed checking pawn!
                        moves.append(mv)
            else:
                # Double check: only king moves are legal
                self.get_king_moves(king_row, king_col, moves)
        else:
            moves = self.get_all_possible_moves()

        if not moves:
            if self.in_check:
                self.checkmate = True
            else:
                self.stalemate = True
                self.draw_reason = "STALEMATE"

        return moves

    def get_all_possible_moves(self):
        moves = []
        board = self.board
        want_color = "w" if self.white_to_move else "b"
        move_funcs = self.move_functions
        for r in range(8):
            row = board[r]
            for c in range(8):
                piece = row[c]
                if piece[0] == want_color:
                    move_funcs[piece[1]](r, c, moves)
        return moves

    def _add_pawn_move(self, start_sq, end_sq, moves):
        end_row = end_sq[0]
        if end_row == 0 or end_row == 7:
            for promo in PROMOTION_PIECES:
                moves.append(Move(start_sq, end_sq, self.board, promotion_piece=promo))
        else:
            moves.append(Move(start_sq, end_sq, self.board))

    def _en_passant_exposes_king(self, r, c, ep_col, king_row, king_col, enemy_color):
        """Return True if removing pawns at (r, c) and (r, ep_col) exposes king on row r."""
        if king_row != r:
            return False
        step = 1 if c > king_col else -1
        col = king_col + step
        row = self.board[r]
        while 0 <= col < 8:
            if col != c and col != ep_col:
                piece = row[col]
                if piece != EMPTY:
                    return piece[0] == enemy_color and piece[1] in ("R", "Q")
            col += step
        return False

    def get_pawn_moves(self, r, c, moves):
        piece_pinned = False
        pin_direction = ()
        for i in range(len(self.pins) - 1, -1, -1):
            p = self.pins[i]
            if p[0] == r and p[1] == c:
                piece_pinned = True
                pin_direction = (p[2], p[3])
                self.pins.pop(i)
                break

        board = self.board
        if self.white_to_move:
            move_dir = -1
            start_row = 6
            enemy_color = "b"
            king_row, king_col = self.white_king_pos
        else:
            move_dir = 1
            start_row = 1
            enemy_color = "w"
            king_row, king_col = self.black_king_pos

        next_r = r + move_dir
        if 0 <= next_r < 8:
            # Forward pushes
            if board[next_r][c] == EMPTY:
                if not piece_pinned or pin_direction == (move_dir, 0):
                    self._add_pawn_move((r, c), (next_r, c), moves)
                    if r == start_row and board[r + 2 * move_dir][c] == EMPTY:
                        moves.append(Move((r, c), (r + 2 * move_dir, c), board))

            # Diagonal captures (left and right)
            for dc in (-1, 1):
                nc = c + dc
                if 0 <= nc < 8:
                    target = board[next_r][nc]
                    if target[0] == enemy_color:
                        if not piece_pinned or pin_direction == (move_dir, dc):
                            self._add_pawn_move((r, c), (next_r, nc), moves)
                    elif (next_r, nc) == self.en_passant_possible:
                        # Must obey BOTH diagonal/vertical pin AND horizontal king-rank check!
                        if not piece_pinned or pin_direction == (move_dir, dc):
                            if not self._en_passant_exposes_king(
                                r, c, nc, king_row, king_col, enemy_color
                            ):
                                moves.append(
                                    Move((r, c), (next_r, nc), board, is_en_passant=True)
                                )

    def get_rook_moves(self, r, c, moves):
        piece_pinned = False
        pin_direction = ()
        for i in range(len(self.pins) - 1, -1, -1):
            p = self.pins[i]
            if p[0] == r and p[1] == c:
                piece_pinned = True
                pin_direction = (p[2], p[3])
                if self.board[r][c][1] != "Q":
                    self.pins.pop(i)
                break

        board = self.board
        enemy_color = "b" if self.white_to_move else "w"
        for dr, dc in STRAIGHT_DIRS:
            if piece_pinned and pin_direction != (dr, dc) and pin_direction != (-dr, -dc):
                continue
            end_r = r + dr
            end_c = c + dc
            while 0 <= end_r < 8 and 0 <= end_c < 8:
                end_piece = board[end_r][end_c]
                if end_piece == EMPTY:
                    moves.append(Move((r, c), (end_r, end_c), board))
                elif end_piece[0] == enemy_color:
                    moves.append(Move((r, c), (end_r, end_c), board))
                    break
                else:
                    break
                end_r += dr
                end_c += dc

    def get_knight_moves(self, r, c, moves):
        for i in range(len(self.pins) - 1, -1, -1):
            p = self.pins[i]
            if p[0] == r and p[1] == c:
                self.pins.pop(i)
                return  # A pinned knight can never move legally

        board = self.board
        ally_color = "w" if self.white_to_move else "b"
        for dr, dc in KNIGHT_DIRS:
            end_r = r + dr
            end_c = c + dc
            if 0 <= end_r < 8 and 0 <= end_c < 8:
                if board[end_r][end_c][0] != ally_color:
                    moves.append(Move((r, c), (end_r, end_c), board))

    def get_bishop_moves(self, r, c, moves):
        piece_pinned = False
        pin_direction = ()
        for i in range(len(self.pins) - 1, -1, -1):
            p = self.pins[i]
            if p[0] == r and p[1] == c:
                piece_pinned = True
                pin_direction = (p[2], p[3])
                self.pins.pop(i)
                break

        board = self.board
        enemy_color = "b" if self.white_to_move else "w"
        for dr, dc in DIAGONAL_DIRS:
            if piece_pinned and pin_direction != (dr, dc) and pin_direction != (-dr, -dc):
                continue
            end_r = r + dr
            end_c = c + dc
            while 0 <= end_r < 8 and 0 <= end_c < 8:
                end_piece = board[end_r][end_c]
                if end_piece == EMPTY:
                    moves.append(Move((r, c), (end_r, end_c), board))
                elif end_piece[0] == enemy_color:
                    moves.append(Move((r, c), (end_r, end_c), board))
                    break
                else:
                    break
                end_r += dr
                end_c += dc

    def get_queen_moves(self, r, c, moves):
        self.get_rook_moves(r, c, moves)
        self.get_bishop_moves(r, c, moves)

    def get_king_moves(self, r, c, moves):
        board = self.board
        ally_color = "w" if self.white_to_move else "b"
        for dr, dc in ALL_DIRS:
            end_r = r + dr
            end_c = c + dc
            if 0 <= end_r < 8 and 0 <= end_c < 8:
                if board[end_r][end_c][0] != ally_color:
                    if ally_color == "w":
                        self.white_king_pos = (end_r, end_c)
                    else:
                        self.black_king_pos = (end_r, end_c)
                    in_check, _, _ = self.check_for_pins_and_checks()
                    if not in_check:
                        moves.append(Move((r, c), (end_r, end_c), board))
                    if ally_color == "w":
                        self.white_king_pos = (r, c)
                    else:
                        self.black_king_pos = (r, c)
        self.get_castle_moves(r, c, moves, ally_color)

    def _is_square_attacked_for_king(self, r, c, ally_color):
        if ally_color == "w":
            orig = self.white_king_pos
            self.white_king_pos = (r, c)
            in_check, _, _ = self.check_for_pins_and_checks()
            self.white_king_pos = orig
        else:
            orig = self.black_king_pos
            self.black_king_pos = (r, c)
            in_check, _, _ = self.check_for_pins_and_checks()
            self.black_king_pos = orig
        return in_check

    def get_castle_moves(self, r, c, moves, ally_color):
        if self.in_check or c != 4:
            return
        expected_row = 7 if self.white_to_move else 0
        if r != expected_row:
            return
        rook_piece = ally_color + "R"
        board = self.board

        # Kingside castling
        ks_flag = CASTLE_WKS if self.white_to_move else CASTLE_BKS
        if (
            (self.castling_mask & ks_flag)
            and board[r][7] == rook_piece
            and board[r][5] == EMPTY
            and board[r][6] == EMPTY
        ):
            if not self._is_square_attacked_for_king(r, 5, ally_color) and not self._is_square_attacked_for_king(
                r, 6, ally_color
            ):
                moves.append(Move((r, c), (r, 6), board, is_castle=True))

        # Queenside castling: b-file (col 1) only needs to be EMPTY, NOT unattacked!
        qs_flag = CASTLE_WQS if self.white_to_move else CASTLE_BQS
        if (
            (self.castling_mask & qs_flag)
            and board[r][0] == rook_piece
            and board[r][3] == EMPTY
            and board[r][2] == EMPTY
            and board[r][1] == EMPTY
        ):
            if not self._is_square_attacked_for_king(r, 3, ally_color) and not self._is_square_attacked_for_king(
                r, 2, ally_color
            ):
                moves.append(Move((r, c), (r, 2), board, is_castle=True))

    def check_for_pins_and_checks(self):
        """Detect king checks and absolute pins along all 8 rays + knight jumps."""
        pins = []
        checks = []
        in_check = False
        board = self.board

        if self.white_to_move:
            enemy_color = "b"
            ally_color = "w"
            start_row, start_col = self.white_king_pos
        else:
            enemy_color = "w"
            ally_color = "b"
            start_row, start_col = self.black_king_pos

        for j in range(8):
            dr, dc = ALL_DIRS[j]
            possible_pin = None
            for i in range(1, 8):
                end_r = start_row + dr * i
                end_c = start_col + dc * i
                if 0 <= end_r < 8 and 0 <= end_c < 8:
                    end_piece = board[end_r][end_c]
                    if end_piece == EMPTY:
                        continue
                    if end_piece[0] == ally_color and end_piece[1] != "K":
                        if possible_pin is None:
                            possible_pin = (end_r, end_c, dr, dc)
                        else:
                            break
                    elif end_piece[0] == enemy_color:
                        pt = end_piece[1]
                        if (
                            (0 <= j <= 3 and pt == "R")
                            or (4 <= j <= 7 and pt == "B")
                            or (
                                i == 1
                                and pt == "p"
                                and (
                                    (enemy_color == "b" and (j == 4 or j == 5))
                                    or (enemy_color == "w" and (j == 6 or j == 7))
                                )
                            )
                            or pt == "Q"
                            or (i == 1 and pt == "K")
                        ):
                            if possible_pin is None:
                                in_check = True
                                checks.append((end_r, end_c, dr, dc))
                            else:
                                pins.append(possible_pin)
                        break
                    else:
                        # Friendly king on its previous square during king move lookahead
                        continue
                else:
                    break

        for dr, dc in KNIGHT_DIRS:
            end_r = start_row + dr
            end_c = start_col + dc
            if 0 <= end_r < 8 and 0 <= end_c < 8:
                end_piece = board[end_r][end_c]
                if end_piece[0] == enemy_color and end_piece[1] == "N":
                    in_check = True
                    checks.append((end_r, end_c, dr, dc))

        return in_check, pins, checks

    # ------------------------------------------------------------------
    # Standard Algebraic Notation (SAN)
    # ------------------------------------------------------------------
    def _compute_san_prefix(self, move, valid_moves=None):
        if move.is_castle:
            return "O-O" if move.end_col == 6 else "O-O-O"

        end_sq = COLS_TO_FILES[move.end_col] + ROWS_TO_RANKS[move.end_row]
        pt = move.piece_moved[1]
        if pt == "p":
            base = (
                f"{COLS_TO_FILES[move.start_col]}x{end_sq}"
                if move.is_capture
                else end_sq
            )
            if move.is_pawn_promotion:
                base += f"={move.promotion_piece}"
            return base

        # Disambiguation for non-pawn pieces
        disambig = ""
        if valid_moves is not None:
            others = [
                m
                for m in valid_moves
                if m is not move
                and m.move_id != move.move_id
                and m.piece_moved == move.piece_moved
                and m.end_row == move.end_row
                and m.end_col == move.end_col
            ]
            if others:
                same_file = any(m.start_col == move.start_col for m in others)
                same_rank = any(m.start_row == move.start_row for m in others)
                if not same_file:
                    disambig = COLS_TO_FILES[move.start_col]
                elif not same_rank:
                    disambig = ROWS_TO_RANKS[move.start_row]
                else:
                    disambig = (
                        COLS_TO_FILES[move.start_col] + ROWS_TO_RANKS[move.start_row]
                    )

        cap = "x" if move.is_capture else ""
        return f"{pt}{disambig}{cap}{end_sq}"
