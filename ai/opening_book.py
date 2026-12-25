"""Curated classical chess opening book indexed by Zobrist hash for instant O(1) lookup."""

import random

from chess_engine.board import GameState

# Classical opening lines in UCI notation (covers major White & Black responses)
_OPENING_LINES = [
    # Italian Game (Giuoco Piano & Two Knights)
    ("Italian Game", ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "c2c3", "g8f6", "d2d3", "d7d6"]),
    ("Italian Two Knights", ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "d2d3", "f8c5", "e1g1", "d7d6"]),
    ("Italian Evans", ["e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "e1g1", "g8f6", "d2d3", "e8g8"]),
    # Ruy Lopez (Spanish Opening)
    ("Ruy Lopez Morphy", ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6", "b5a4", "g8f6", "e1g1", "f8e7"]),
    ("Ruy Lopez Berlin", ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6", "e1g1", "f6e4", "d2d4", "f8e7"]),
    # Scotch Game
    ("Scotch Game", ["e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4", "f3d4", "g8f6", "b1c3", "f8b4"]),
    # Petrov Defense
    ("Petrov Defense", ["e2e4", "e7e5", "g1f3", "g8f6", "f3e5", "d7d6", "e5f3", "f6e4", "d2d4", "d6d5"]),
    # Sicilian Defense (Open, Najdorf, Dragon, Classical, Alapin)
    ("Sicilian Najdorf", ["e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "a7a6"]),
    ("Sicilian Dragon", ["e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "g7g6"]),
    ("Sicilian Sveshnikov", ["e2e4", "c7c5", "g1f3", "b8c6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "e7e5"]),
    ("Sicilian Alapin", ["e2e4", "c7c5", "c2c3", "g8f6", "e4e5", "f6d5", "d2d4", "c5d4", "g1f3", "b8c6"]),
    ("Sicilian Closed", ["e2e4", "c7c5", "b1c3", "b8c6", "g2g3", "g7g6", "f1g2", "f8g7", "d2d3", "d7d6"]),
    # French Defense
    ("French Advance", ["e2e4", "e7e6", "d2d4", "d7d5", "e4e5", "c7c5", "c2c3", "b8c6", "g1f3", "d8b6"]),
    ("French Classical", ["e2e4", "e7e6", "d2d4", "d7d5", "b1c3", "g8f6", "e4e5", "f6d7", "f2f4", "c7c5"]),
    ("French Tarrasch", ["e2e4", "e7e6", "d2d4", "d7d5", "b1d2", "g8f6", "e4e5", "f6d7", "f1d3", "c7c5"]),
    # Caro-Kann Defense
    ("Caro-Kann Classical", ["e2e4", "c7c6", "d2d4", "d7d5", "b1c3", "d5e4", "c3e4", "c8f5", "e4g3", "f5g6"]),
    ("Caro-Kann Advance", ["e2e4", "c7c6", "d2d4", "d7d5", "e4e5", "c8f5", "g1f3", "e7e6", "f1e2", "c6c5"]),
    # Scandinavian Defense
    ("Scandinavian", ["e2e4", "d7d5", "e4d5", "d8d5", "b1c3", "d5a5", "d2d4", "g8f6", "g1f3", "c8f5"]),
    # Queen's Gambit Declined & Accepted & Slav
    ("Queen's Gambit Declined", ["d2d4", "d7d5", "c2c4", "e7e6", "b1c3", "g8f6", "c1g5", "f8e7", "e2e3", "e8g8"]),
    ("Queen's Gambit Accepted", ["d2d4", "d7d5", "c2c4", "d5c4", "g1f3", "g8f6", "e2e3", "e7e6", "f1c4", "c7c5"]),
    ("Slav Defense", ["d2d4", "d7d5", "c2c4", "c7c6", "g1f3", "g8f6", "b1c3", "d5c4", "a2a4", "c8f5"]),
    # London System
    ("London System", ["d2d4", "d7d5", "c1f4", "g8f6", "e2e3", "c7c5", "c2c3", "b8c6", "b1d2", "e7e6"]),
    ("London vs KID", ["d2d4", "g8f6", "c1f4", "g7g6", "e2e3", "f8g7", "g1f3", "e8g8", "f1e2", "d7d6"]),
    # King's Indian & Nimzo-Indian & Queen's Indian
    ("King's Indian Classical", ["d2d4", "g8f6", "c2c4", "g7g6", "b1c3", "f8g7", "e2e4", "d7d6", "g1f3", "e8g8"]),
    ("Nimzo-Indian", ["d2d4", "g8f6", "c2c4", "e7e6", "b1c3", "f8b4", "e2e3", "e8g8", "f1d3", "d7d5"]),
    ("Queen's Indian", ["d2d4", "g8f6", "c2c4", "e7e6", "g1f3", "b7b6", "g2g3", "c8b7", "f1g2", "f8e7"]),
    # English Opening
    ("English Symmetrical", ["c2c4", "c7c5", "b1c3", "b8c6", "g2g3", "g7g6", "f1g2", "f8g7", "g1f3", "g8f6"]),
    ("English Reversed Sicilian", ["c2c4", "e7e5", "b1c3", "g8f6", "g1f3", "b8c6", "g2g3", "f8b4", "f1g2", "e8g8"]),
    # Reti Opening
    ("Reti Opening", ["g1f3", "d7d5", "g2g3", "g8f6", "f1g2", "c7c6", "e1g1", "c8f5", "d2d3", "e7e6"]),
]


class OpeningBook:
    """In-memory Zobrist-indexed opening book built from classical lines."""

    def __init__(self):
        self._table: dict[int, dict[str, int]] = {}
        self._names: dict[int, str] = {}
        self._build()

    def _build(self):
        for name, line in _OPENING_LINES:
            gs = GameState()
            for ply, uci in enumerate(line):
                valid_moves = gs.get_valid_moves()
                matched = None
                for mv in valid_moves:
                    if mv.uci() == uci:
                        matched = mv
                        break
                if matched is None:
                    break
                h = gs.zobrist_hash
                bucket = self._table.setdefault(h, {})
                bucket[uci] = bucket.get(uci, 0) + 1
                gs.make_move(matched)
                # Record opening name from ply >= 1 (after move 1..end)
                if ply >= 1:
                    self._names.setdefault(gs.zobrist_hash, name)

    def get_opening_name(self, gs: GameState) -> str:
        """Return the recognized classical opening name for the current position, or ''."""
        return self._names.get(gs.zobrist_hash, "")

    def probe(self, gs: GameState, valid_moves: list):
        """Return a weighted-random legal Move from the opening book, or None."""
        bucket = self._table.get(gs.zobrist_hash)
        if not bucket:
            return None

        uci_to_move = {m.uci(): m for m in valid_moves}
        candidates = []
        weights = []
        for uci, weight in bucket.items():
            mv = uci_to_move.get(uci)
            if mv is not None:
                candidates.append(mv)
                weights.append(weight)
        if not candidates:
            return None
        return random.choices(candidates, weights=weights, k=1)[0]


OPENING_BOOK = OpeningBook()
