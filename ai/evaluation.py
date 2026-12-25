"""Tapered static chess evaluation in centipawns (White-positive perspective)."""

from chess_engine.constants import EMPTY

# Base material values in centipawns (Midgame / Endgame)
MG_VALUE = {"p": 100, "N": 320, "B": 335, "R": 500, "Q": 925, "K": 0}
EG_VALUE = {"p": 115, "N": 305, "B": 335, "R": 525, "Q": 950, "K": 0}

# Phase weights (total starting phase = 4*1 + 4*1 + 4*2 + 2*4 = 24)
PHASE_WEIGHT = {"p": 0, "N": 1, "B": 1, "R": 2, "Q": 4, "K": 0}
MAX_PHASE = 24

# Piece-Square Tables from White's perspective (row 0 = rank 8, row 7 = rank 1)
PAWN_MG = (
    (0,   0,   0,   0,   0,   0,   0,   0),
    (50,  50,  50,  50,  50,  50,  50,  50),
    (12,  14,  22,  32,  32,  22,  14,  12),
    (5,   6,  12,  26,  26,  12,   6,   5),
    (0,   0,   4,  22,  22,   4,   0,   0),
    (4,  -4,  -8,   2,   2,  -8,  -4,   4),
    (5,  10,  10, -22, -22,  10,  10,   5),
    (0,   0,   0,   0,   0,   0,   0,   0),
)

PAWN_EG = (
    (0,   0,   0,   0,   0,   0,   0,   0),
    (80,  80,  80,  80,  80,  80,  80,  80),
    (45,  45,  45,  45,  45,  45,  45,  45),
    (25,  25,  25,  25,  25,  25,  25,  25),
    (10,  10,  10,  10,  10,  10,  10,  10),
    (0,   0,   0,   0,   0,   0,   0,   0),
    (-5, -5,  -5,  -5,  -5,  -5,  -5,  -5),
    (0,   0,   0,   0,   0,   0,   0,   0),
)

KNIGHT_MG = (
    (-50, -40, -30, -30, -30, -30, -40, -50),
    (-40, -20,   0,   5,   5,   0, -20, -40),
    (-30,   5,  14,  18,  18,  14,   5, -30),
    (-30,   5,  18,  24,  24,  18,   5, -30),
    (-30,   2,  16,  22,  22,  16,   2, -30),
    (-30,   5,  12,  16,  16,  12,   5, -30),
    (-40, -20,   0,   4,   4,   0, -20, -40),
    (-50, -35, -25, -25, -25, -25, -35, -50),
)

KNIGHT_EG = (
    (-45, -35, -25, -25, -25, -25, -35, -45),
    (-35, -18,  -5,   0,   0,  -5, -18, -35),
    (-25,  -5,  10,  15,  15,  10,  -5, -25),
    (-25,   0,  15,  20,  20,  15,   0, -25),
    (-25,   0,  15,  20,  20,  15,   0, -25),
    (-25,  -5,  10,  15,  15,  10,  -5, -25),
    (-35, -18,  -5,   0,   0,  -5, -18, -35),
    (-45, -35, -25, -25, -25, -25, -35, -45),
)

BISHOP_MG = (
    (-20, -10, -10, -10, -10, -10, -10, -20),
    (-10,   4,   0,   0,   0,   0,   4, -10),
    (-10,   4,  10,  12,  12,  10,   4, -10),
    (-10,   6,  10,  14,  14,  10,   6, -10),
    (-10,   2,  12,  14,  14,  12,   2, -10),
    (-10,  10,  10,  10,  10,  10,  10, -10),
    (-10,  10,   0,   2,   2,   0,  10, -10),
    (-20, -10, -10, -10, -10, -10, -10, -20),
)

BISHOP_EG = (
    (-15, -10, -10, -10, -10, -10, -10, -15),
    (-10,   0,   0,   0,   0,   0,   0, -10),
    (-10,   0,   8,  10,  10,   8,   0, -10),
    (-10,   0,  10,  14,  14,  10,   0, -10),
    (-10,   0,  10,  14,  14,  10,   0, -10),
    (-10,   0,   8,  10,  10,   8,   0, -10),
    (-10,   0,   0,   0,   0,   0,   0, -10),
    (-15, -10, -10, -10, -10, -10, -10, -15),
)

ROOK_MG = (
    ( 0,  0,  2,  6,  6,  2,  0,  0),
    ( 8, 12, 12, 14, 14, 12, 12,  8),
    (-4,  0,  0,  0,  0,  0,  0, -4),
    (-4,  0,  0,  0,  0,  0,  0, -4),
    (-4,  0,  0,  0,  0,  0,  0, -4),
    (-4,  0,  0,  0,  0,  0,  0, -4),
    (-4,  0,  0,  0,  0,  0,  0, -4),
    ( 0,  0,  4, 10, 10,  4,  0,  0),
)

ROOK_EG = (
    ( 6,  6,  6,  8,  8,  6,  6,  6),
    (10, 12, 12, 14, 14, 12, 12, 10),
    ( 2,  2,  2,  4,  4,  2,  2,  2),
    ( 0,  0,  0,  2,  2,  0,  0,  0),
    ( 0,  0,  0,  2,  2,  0,  0,  0),
    ( 0,  0,  0,  0,  0,  0,  0,  0),
    ( 0,  0,  0,  0,  0,  0,  0,  0),
    (-2,  0,  0,  2,  2,  0,  0, -2),
)

QUEEN_MG = (
    (-20, -10, -10,  -5,  -5, -10, -10, -20),
    (-10,   0,   2,   0,   0,   0,   0, -10),
    (-10,   2,   6,   6,   6,   6,   2, -10),
    ( -5,   0,   6,   8,   8,   6,   0,  -5),
    ( -2,   0,   6,   8,   8,   6,   0,  -5),
    (-10,   0,   6,   6,   6,   6,   0, -10),
    (-10,   0,   4,   2,   2,   0,   0, -10),
    (-20, -10, -10,  -5,  -5, -10, -10, -20),
)

QUEEN_EG = (
    (-20, -10, -10,  -5,  -5, -10, -10, -20),
    (-10,   0,   0,   0,   0,   0,   0, -10),
    (-10,   0,   8,   8,   8,   8,   0, -10),
    ( -5,   0,   8,  12,  12,   8,   0,  -5),
    ( -5,   0,   8,  12,  12,   8,   0,  -5),
    (-10,   0,   8,   8,   8,   8,   0, -10),
    (-10,   0,   0,   0,   0,   0,   0, -10),
    (-20, -10, -10,  -5,  -5, -10, -10, -20),
)

# Midgame King prefers castled safety; Endgame King marches to the center!
KING_MG = (
    (-35, -45, -45, -55, -55, -45, -45, -35),
    (-35, -45, -45, -55, -55, -45, -45, -35),
    (-30, -40, -40, -50, -50, -40, -40, -30),
    (-30, -40, -40, -50, -50, -40, -40, -30),
    (-20, -30, -30, -40, -40, -30, -30, -20),
    (-10, -20, -20, -25, -25, -20, -20, -10),
    ( 18,  20,  -2,  -5,  -5,  -2,  20,  18),
    ( 22,  32,  12,  -2,   0,  12,  32,  22),
)

KING_EG = (
    (-45, -30, -25, -20, -20, -25, -30, -45),
    (-25, -15,  -5,   0,   0,  -5, -15, -25),
    (-20,  -5,  15,  22,  22,  15,  -5, -20),
    (-20,   0,  22,  30,  30,  22,   0, -20),
    (-20,   0,  22,  30,  30,  22,   0, -20),
    (-20,  -5,  15,  22,  22,  15,  -5, -20),
    (-25, -15,  -5,   0,   0,  -5, -15, -25),
    (-45, -30, -25, -20, -20, -25, -30, -45),
)

MG_PST_WHITE = {
    "p": PAWN_MG, "N": KNIGHT_MG, "B": BISHOP_MG,
    "R": ROOK_MG, "Q": QUEEN_MG, "K": KING_MG,
}
EG_PST_WHITE = {
    "p": PAWN_EG, "N": KNIGHT_EG, "B": BISHOP_EG,
    "R": ROOK_EG, "Q": QUEEN_EG, "K": KING_EG,
}

# Pre-flipped tables for Black for zero-overhead lookup
MG_PST_BLACK = {k: tuple(reversed(v)) for k, v in MG_PST_WHITE.items()}
EG_PST_BLACK = {k: tuple(reversed(v)) for k, v in EG_PST_WHITE.items()}

# Passed pawn rank bonuses (indexed by advancement 0..7)
PASSED_PAWN_MG = (0, 5, 10, 18, 32, 55, 85, 0)
PASSED_PAWN_EG = (0, 10, 18, 32, 58, 95, 145, 0)


def evaluate_board(gs) -> int:
    """
    Static evaluation in centipawns from White's perspective (+ = White better).
    Uses Tapered Midgame/Endgame PST + Bishop pair + Pawn structure + Rook files + King shield.
    """
    board = gs.board
    mg_score = 0
    eg_score = 0
    phase = 0

    w_bishops = 0
    b_bishops = 0
    w_pawns_file = [0, 0, 0, 0, 0, 0, 0, 0]
    b_pawns_file = [0, 0, 0, 0, 0, 0, 0, 0]
    w_pawn_min_row = [8, 8, 8, 8, 8, 8, 8, 8]  # furthest advanced white pawn (smaller row)
    b_pawn_max_row = [-1, -1, -1, -1, -1, -1, -1, -1]  # furthest advanced black pawn (larger row)
    w_rooks = []
    b_rooks = []

    for r in range(8):
        row = board[r]
        for c in range(8):
            piece = row[c]
            if piece == EMPTY:
                continue
            color = piece[0]
            pt = piece[1]
            phase += PHASE_WEIGHT[pt]

            if color == "w":
                mg_score += MG_VALUE[pt] + MG_PST_WHITE[pt][r][c]
                eg_score += EG_VALUE[pt] + EG_PST_WHITE[pt][r][c]
                if pt == "p":
                    w_pawns_file[c] += 1
                    if r < w_pawn_min_row[c]:
                        w_pawn_min_row[c] = r
                elif pt == "B":
                    w_bishops += 1
                elif pt == "R":
                    w_rooks.append(c)
            else:
                mg_score -= MG_VALUE[pt] + MG_PST_BLACK[pt][r][c]
                eg_score -= EG_VALUE[pt] + EG_PST_BLACK[pt][r][c]
                if pt == "p":
                    b_pawns_file[c] += 1
                    if r > b_pawn_max_row[c]:
                        b_pawn_max_row[c] = r
                elif pt == "B":
                    b_bishops += 1
                elif pt == "R":
                    b_rooks.append(c)

    # 1. Bishop pair bonus
    if w_bishops >= 2:
        mg_score += 30
        eg_score += 45
    if b_bishops >= 2:
        mg_score -= 30
        eg_score -= 45

    # 2. Pawn structure: doubled, isolated, and passed pawns
    for c in range(8):
        wc = w_pawns_file[c]
        if wc > 0:
            if wc > 1:
                penalty = 14 * (wc - 1)
                mg_score -= penalty
                eg_score -= penalty + 4 * (wc - 1)
            left_has = c > 0 and w_pawns_file[c - 1] > 0
            right_has = c < 7 and w_pawns_file[c + 1] > 0
            if not left_has and not right_has:
                mg_score -= 12
                eg_score -= 15
            # Passed pawn check for the most advanced white pawn on file c
            wr = w_pawn_min_row[c]
            blocked = False
            for adj in range(max(0, c - 1), min(7, c + 1) + 1):
                if b_pawns_file[adj] > 0:
                    # Any black pawn strictly ahead of wr (smaller row index) blocks/stops it
                    for br in range(1, wr):
                        if board[br][adj] == "bp":
                            blocked = True
                            break
                    if blocked:
                        break
            if not blocked:
                adv = 7 - wr
                mg_score += PASSED_PAWN_MG[adv]
                eg_score += PASSED_PAWN_EG[adv]

        bc = b_pawns_file[c]
        if bc > 0:
            if bc > 1:
                penalty = 14 * (bc - 1)
                mg_score += penalty
                eg_score += penalty + 4 * (bc - 1)
            left_has = c > 0 and b_pawns_file[c - 1] > 0
            right_has = c < 7 and b_pawns_file[c + 1] > 0
            if not left_has and not right_has:
                mg_score += 12
                eg_score += 15
            br = b_pawn_max_row[c]
            blocked = False
            for adj in range(max(0, c - 1), min(7, c + 1) + 1):
                if w_pawns_file[adj] > 0:
                    for wr in range(br + 1, 7):
                        if board[wr][adj] == "wp":
                            blocked = True
                            break
                    if blocked:
                        break
            if not blocked:
                adv = br
                mg_score -= PASSED_PAWN_MG[adv]
                eg_score -= PASSED_PAWN_EG[adv]

    # 3. Rooks on open / semi-open files
    for c in w_rooks:
        if w_pawns_file[c] == 0:
            if b_pawns_file[c] == 0:
                mg_score += 22
                eg_score += 15
            else:
                mg_score += 11
                eg_score += 8
    for c in b_rooks:
        if b_pawns_file[c] == 0:
            if w_pawns_file[c] == 0:
                mg_score -= 22
                eg_score -= 15
            else:
                mg_score -= 11
                eg_score -= 8

    # 4. Midgame King pawn shield
    wk_r, wk_c = gs.white_king_pos
    if wk_r >= 6 and (wk_c <= 2 or wk_c >= 5):
        shield = 0
        for sc in range(max(0, wk_c - 1), min(7, wk_c + 1) + 1):
            if board[6][sc] == "wp":
                shield += 12
            elif board[5][sc] == "wp":
                shield += 6
        mg_score += shield

    bk_r, bk_c = gs.black_king_pos
    if bk_r <= 1 and (bk_c <= 2 or bk_c >= 5):
        shield = 0
        for sc in range(max(0, bk_c - 1), min(7, bk_c + 1) + 1):
            if board[1][sc] == "bp":
                shield += 12
            elif board[2][sc] == "bp":
                shield += 6
        mg_score -= shield

    # Tapered blend between midgame and endgame
    mg_phase = phase if phase <= MAX_PHASE else MAX_PHASE
    eg_phase = MAX_PHASE - mg_phase
    score = (mg_score * mg_phase + eg_score * eg_phase) // MAX_PHASE
    return score


def evaluate_for_side(gs) -> int:
    """Return static evaluation from the perspective of the side to move (for Negamax)."""
    score = evaluate_board(gs)
    return score if gs.white_to_move else -score
