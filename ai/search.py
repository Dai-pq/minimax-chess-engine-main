"""High-performance Negamax Alpha-Beta engine with PVS, Null Move Pruning, LMR, Quiescence, TT, and Iterative Deepening."""

from dataclasses import dataclass, field
import random
import threading
import time

from ai.evaluation import MG_VALUE, evaluate_for_side
from ai.opening_book import OPENING_BOOK
from chess_engine.board import GameState
from chess_engine.constants import EMPTY, ZOBRIST_EP_FILE, ZOBRIST_SIDE

INFINITY = 1_000_000
CHECKMATE = 100_000
MATE_THRESHOLD = 90_000

# Transposition table bound flags
TT_EXACT = 0
TT_LOWER = 1
TT_UPPER = 2
MAX_TT_ENTRIES = 250_000

# Difficulty configurations: level -> config dict
DIFFICULTIES = {
    1: {
        "name": "EASY",
        "max_depth": 2,
        "time_limit": 0.6,
        "use_book": False,
        "noise_cp": 35,
    },
    2: {
        "name": "NORMAL",
        "max_depth": 3,
        "time_limit": 1.5,
        "use_book": True,
        "noise_cp": 8,
    },
    3: {
        "name": "HARD",
        "max_depth": 4,
        "time_limit": 2.5,
        "use_book": True,
        "noise_cp": 0,
    },
    4: {
        "name": "MASTER",
        "max_depth": 6,
        "time_limit": 4.0,
        "use_book": True,
        "noise_cp": 0,
    },
}


class _SearchTimeout(Exception):
    """Internal signal to unwind recursion cleanly when time expires or stop is requested."""


@dataclass
class SearchResult:
    move: object = None
    score_cp: int = 0  # Always from White's perspective (+ = White better)
    depth: int = 0
    nodes: int = 0
    elapsed: float = 0.0
    from_book: bool = False
    pv: list = field(default_factory=list)


def _has_non_pawn_material(gs: GameState) -> bool:
    color = "w" if gs.white_to_move else "b"
    for row in gs.board:
        for piece in row:
            if piece != EMPTY and piece[0] == color and piece[1] not in ("p", "K"):
                return True
    return False


class SearchEngine:
    """Stateful search engine maintaining Transposition Table, Killer & History tables."""

    def __init__(self, difficulty: int = 2):
        self.difficulty = difficulty if difficulty in DIFFICULTIES else 2
        self.tt: dict[int, tuple[int, int, int, int]] = {}
        self.killers: dict[int, list[int]] = {}
        self.history: dict[tuple[str, int, int], int] = {}

        self.nodes = 0
        self._deadline = 0.0
        self._stop_event: threading.Event | None = None

    def set_difficulty(self, level: int):
        if level in DIFFICULTIES:
            self.difficulty = level

    def get_difficulty_name(self) -> str:
        return DIFFICULTIES[self.difficulty]["name"]

    def get_difficulty_depth(self) -> int:
        return DIFFICULTIES[self.difficulty]["max_depth"]

    def clear_tables(self):
        self.tt.clear()
        self.killers.clear()
        self.history.clear()

    def find_best_move(
        self,
        gs: GameState,
        valid_moves: list | None = None,
        max_depth: int | None = None,
        time_limit: float | None = None,
        use_book: bool | None = None,
        stop_event: threading.Event | None = None,
    ) -> SearchResult:
        """Run Iterative Deepening Negamax search and return a SearchResult."""
        cfg = DIFFICULTIES[self.difficulty]
        target_depth = max_depth if max_depth is not None else cfg["max_depth"]
        limit_sec = time_limit if time_limit is not None else cfg["time_limit"]
        book_enabled = use_book if use_book is not None else cfg["use_book"]
        noise_cp = cfg["noise_cp"] if max_depth is None else 0

        work_gs = gs.clone()
        moves = valid_moves[:] if valid_moves is not None else work_gs.get_valid_moves()
        start_time = time.perf_counter()

        if not moves:
            return SearchResult(move=None, score_cp=0, depth=0, nodes=0, elapsed=0.0)

        # Single legal move: respond immediately
        if len(moves) == 1:
            eval_white = evaluate_for_side(work_gs)
            if not work_gs.white_to_move:
                eval_white = -eval_white
            return SearchResult(
                move=moves[0],
                score_cp=eval_white,
                depth=1,
                nodes=1,
                elapsed=time.perf_counter() - start_time,
            )

        # Opening book lookup
        if book_enabled and len(work_gs.move_log) < 12:
            book_move = OPENING_BOOK.probe(work_gs, moves)
            if book_move is not None:
                eval_white = evaluate_for_side(work_gs)
                if not work_gs.white_to_move:
                    eval_white = -eval_white
                return SearchResult(
                    move=book_move,
                    score_cp=eval_white,
                    depth=0,
                    nodes=1,
                    elapsed=time.perf_counter() - start_time,
                    from_book=True,
                )

        if len(self.tt) > MAX_TT_ENTRIES:
            self.tt.clear()
        self.killers.clear()
        for k in list(self.history.keys()):
            self.history[k] >>= 1

        self.nodes = 0
        self._stop_event = stop_event
        self._deadline = start_time + limit_sec

        best_move = moves[0]
        best_score_side = 0
        completed_depth = 0
        root_scores: list[tuple[int, object]] = []

        for depth in range(1, target_depth + 1):
            try:
                cur_best_move, cur_score, cur_root_scores = self._search_root(
                    work_gs, moves, depth, best_move, noise_cp
                )
                if cur_best_move is not None:
                    best_move = cur_best_move
                    best_score_side = cur_score
                    completed_depth = depth
                    root_scores = cur_root_scores

                if abs(best_score_side) >= MATE_THRESHOLD:
                    break
                if time.perf_counter() - start_time >= limit_sec * 0.6 and depth >= 2:
                    break
            except _SearchTimeout:
                break

        if noise_cp > 0 and root_scores and abs(best_score_side) < MATE_THRESHOLD:
            near_best = [
                mv for sc, mv in root_scores if sc >= best_score_side - noise_cp
            ]
            if near_best:
                best_move = random.choice(near_best)

        score_white = best_score_side if work_gs.white_to_move else -best_score_side
        elapsed = time.perf_counter() - start_time
        pv = self._extract_pv(work_gs, max_len=min(6, max(1, completed_depth)))

        return SearchResult(
            move=best_move,
            score_cp=score_white,
            depth=completed_depth,
            nodes=self.nodes,
            elapsed=elapsed,
            from_book=False,
            pv=pv,
        )

    def _check_time(self):
        if self._stop_event is not None and self._stop_event.is_set():
            raise _SearchTimeout()
        if time.perf_counter() >= self._deadline:
            raise _SearchTimeout()

    def _search_root(
        self, gs: GameState, moves: list, depth: int, prev_best_move, noise_cp: int = 0
    ):
        tt_move_id = prev_best_move.move_id if prev_best_move is not None else 0
        ordered = self._order_moves(moves, ply=0, tt_move_id=tt_move_id)

        alpha = -INFINITY
        beta = INFINITY
        best_move = ordered[0]
        best_score = -INFINITY
        root_scores = []

        for idx, move in enumerate(ordered):
            if (self.nodes & 511) == 0 and depth > 1:
                self._check_time()

            gs.make_move(move)
            if idx == 0:
                score = -self._negamax(gs, depth - 1, -beta, -alpha, ply=1, allow_null=True)
            elif noise_cp > 0:
                # Keep window wide enough below alpha so fail-low blunders score strictly < alpha - noise_cp
                win_low = max(-INFINITY, alpha - noise_cp - 1)
                score = -self._negamax(gs, depth - 1, -beta, -win_low, ply=1, allow_null=True)
            else:
                # Principal Variation Search (zero-window probe first)
                score = -self._negamax(gs, depth - 1, -alpha - 1, -alpha, ply=1, allow_null=True)
                if alpha < score < beta:
                    score = -self._negamax(gs, depth - 1, -beta, -alpha, ply=1, allow_null=True)
            gs.undo_move()

            root_scores.append((score, move))
            if score > best_score:
                best_score = score
                best_move = move
            if score > alpha:
                alpha = score

        self.tt[gs.zobrist_hash] = (depth, TT_EXACT, best_score, best_move.move_id)
        return best_move, best_score, root_scores

    def _negamax(
        self,
        gs: GameState,
        depth: int,
        alpha: int,
        beta: int,
        ply: int,
        allow_null: bool,
    ) -> int:
        self.nodes += 1
        if (self.nodes & 511) == 0:
            self._check_time()

        # Repetition / 50-move / Insufficient material draws
        if gs.position_counts.get(gs.zobrist_hash, 0) >= 2 and ply > 0:
            return 0
        if gs.halfmove_clock >= 100 or gs.is_insufficient_material():
            return 0

        alpha_orig = alpha
        tt_move_id = 0
        tt_entry = self.tt.get(gs.zobrist_hash)
        if tt_entry is not None:
            tt_depth, tt_flag, tt_score, tt_move_id = tt_entry
            if tt_depth >= depth:
                adj_score = tt_score
                if adj_score > MATE_THRESHOLD:
                    adj_score -= ply
                elif adj_score < -MATE_THRESHOLD:
                    adj_score += ply

                if tt_flag == TT_EXACT:
                    return adj_score
                if tt_flag == TT_LOWER:
                    if adj_score > alpha:
                        alpha = adj_score
                elif tt_flag == TT_UPPER:
                    if adj_score < beta:
                        beta = adj_score
                if alpha >= beta:
                    return adj_score

        if depth <= 0:
            return self._quiescence(gs, alpha, beta, q_ply=0)

        moves = gs.get_valid_moves()
        if not moves:
            if gs.in_check:
                return -(CHECKMATE - ply)
            return 0

        in_check = gs.in_check
        is_pv = (beta - alpha) > 1

        # Null Move Pruning (skip turn when not in check and non-pawn material exists)
        if (
            allow_null
            and not in_check
            and not is_pv
            and depth >= 3
            and _has_non_pawn_material(gs)
        ):
            # Make null move (O(1) Zobrist hash update)
            old_ep = gs.en_passant_possible
            old_hash = gs.zobrist_hash
            old_ep_idx = old_ep[1] if old_ep else 8
            gs.white_to_move = not gs.white_to_move
            gs.en_passant_possible = ()
            gs.zobrist_hash = old_hash ^ ZOBRIST_SIDE ^ ZOBRIST_EP_FILE[old_ep_idx] ^ ZOBRIST_EP_FILE[8]
            r_reduce = 2 if depth <= 4 else 3
            null_score = -self._negamax(
                gs, depth - 1 - r_reduce, -beta, -beta + 1, ply + 1, allow_null=False
            )
            # Undo null move
            gs.white_to_move = not gs.white_to_move
            gs.en_passant_possible = old_ep
            gs.zobrist_hash = old_hash
            if null_score >= beta and abs(null_score) < MATE_THRESHOLD:
                return beta

        ordered = self._order_moves(moves, ply=ply, tt_move_id=tt_move_id)
        best_score = -INFINITY
        best_move_id = ordered[0].move_id

        for idx, move in enumerate(ordered):
            gs.make_move(move)

            if idx == 0:
                score = -self._negamax(gs, depth - 1, -beta, -alpha, ply + 1, allow_null=True)
            else:
                # Late Move Reductions (LMR) for quiet late moves
                reduce = 0
                if (
                    depth >= 3
                    and idx >= 4
                    and not in_check
                    and not move.is_capture
                    and not move.is_pawn_promotion
                ):
                    reduce = 1

                score = -self._negamax(
                    gs, depth - 1 - reduce, -alpha - 1, -alpha, ply + 1, allow_null=True
                )
                if reduce > 0 and score > alpha:
                    score = -self._negamax(
                        gs, depth - 1, -alpha - 1, -alpha, ply + 1, allow_null=True
                    )
                if alpha < score < beta:
                    score = -self._negamax(
                        gs, depth - 1, -beta, -alpha, ply + 1, allow_null=True
                    )

            gs.undo_move()

            if score > best_score:
                best_score = score
                best_move_id = move.move_id
            if score > alpha:
                alpha = score
            if alpha >= beta:
                if not move.is_capture and not move.is_pawn_promotion:
                    self._record_killer(ply, move.move_id)
                    key = (move.piece_moved, move.end_row, move.end_col)
                    self.history[key] = self.history.get(key, 0) + depth * depth
                break

        store_score = best_score
        if store_score > MATE_THRESHOLD:
            store_score += ply
        elif store_score < -MATE_THRESHOLD:
            store_score -= ply

        if best_score <= alpha_orig:
            flag = TT_UPPER
        elif best_score >= beta:
            flag = TT_LOWER
        else:
            flag = TT_EXACT

        self.tt[gs.zobrist_hash] = (depth, flag, store_score, best_move_id)
        return best_score

    def _quiescence(self, gs: GameState, alpha: int, beta: int, q_ply: int) -> int:
        """Search tactical captures & promotions until the position stabilizes."""
        self.nodes += 1
        if (self.nodes & 511) == 0:
            self._check_time()

        stand_pat = evaluate_for_side(gs)
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat

        if q_ply >= 4:
            return stand_pat

        moves = gs.get_valid_moves()
        if not moves:
            if gs.in_check:
                return -(CHECKMATE - 50 - q_ply)
            return 0

        if gs.in_check:
            tactical = moves
        else:
            tactical = [
                m
                for m in moves
                if m.is_capture or (m.is_pawn_promotion and m.promotion_piece == "Q")
            ]
        if not tactical:
            return stand_pat

        tactical.sort(key=self._capture_score, reverse=True)

        for move in tactical:
            if not gs.in_check and not move.is_pawn_promotion:
                victim_val = MG_VALUE.get(move.piece_captured[1], 0)
                attacker_val = MG_VALUE.get(move.piece_moved[1], 0)
                # Delta pruning
                if stand_pat + victim_val + 160 < alpha:
                    continue
                # Skip obviously bad deep captures
                if q_ply >= 2 and victim_val + 150 < attacker_val:
                    continue

            gs.make_move(move)
            score = -self._quiescence(gs, -beta, -alpha, q_ply + 1)
            gs.undo_move()

            if score >= beta:
                return beta
            if score > alpha:
                alpha = score

        return alpha

    @staticmethod
    def _capture_score(move) -> int:
        score = 0
        if move.is_capture:
            victim = MG_VALUE.get(move.piece_captured[1], 0)
            attacker = MG_VALUE.get(move.piece_moved[1], 0)
            score += 10 * victim - attacker
        if move.is_pawn_promotion:
            score += MG_VALUE.get(move.promotion_piece, 0)
        return score

    def _record_killer(self, ply: int, move_id: int):
        slots = self.killers.get(ply)
        if slots is None:
            self.killers[ply] = [move_id]
        elif move_id != slots[0]:
            self.killers[ply] = [move_id, slots[0]]

    def _order_moves(self, moves: list, ply: int, tt_move_id: int) -> list:
        killers = self.killers.get(ply, ())
        k0 = killers[0] if len(killers) > 0 else -1
        k1 = killers[1] if len(killers) > 1 else -1
        history = self.history

        def move_priority(m):
            mid = m.move_id
            if mid == tt_move_id:
                return 1_000_000
            if m.is_capture:
                victim = MG_VALUE.get(m.piece_captured[1], 0)
                attacker = MG_VALUE.get(m.piece_moved[1], 0)
                return 100_000 + 10 * victim - attacker
            if m.is_pawn_promotion:
                return 90_000 + MG_VALUE.get(m.promotion_piece, 0)
            if mid == k0:
                return 80_000
            if mid == k1:
                return 79_000
            return history.get((m.piece_moved, m.end_row, m.end_col), 0)

        return sorted(moves, key=move_priority, reverse=True)

    def _extract_pv(self, gs: GameState, max_len: int = 6) -> list:
        pv = []
        seen = set()
        work = gs.clone()
        for _ in range(max_len):
            h = work.zobrist_hash
            if h in seen:
                break
            seen.add(h)
            entry = self.tt.get(h)
            if entry is None:
                break
            best_id = entry[3]
            valid = work.get_valid_moves()
            matched = None
            for mv in valid:
                if mv.move_id == best_id:
                    matched = mv
                    break
            if matched is None:
                break
            pv.append(matched)
            work.make_move(matched)
        return pv
