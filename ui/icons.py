"""2x supersampled anti-aliased vector icon renderer cached as Pygame surfaces."""

import math
import pygame as p

_ICON_CACHE: dict[tuple[str, int, tuple[int, int, int, int]], p.Surface] = {}


def _to_rgba(color) -> tuple[int, int, int, int]:
    c = p.Color(color)
    return (c.r, c.g, c.b, c.a)


def get_icon(name: str, size: int = 18, color=(241, 245, 249)) -> p.Surface:
    """Return a cached, 2x-supersampled anti-aliased icon surface of shape (size, size)."""
    rgba = _to_rgba(color)
    key = (name, size, rgba)
    cached = _ICON_CACHE.get(key)
    if cached is not None:
        return cached

    s = size * 2  # Supersample 2x for razor-sharp anti-aliasing
    surf = p.Surface((s, s), p.SRCALPHA)
    col = p.Color(*rgba)
    cx, cy = s // 2, s // 2
    lw = max(2, s // 10)

    if name == "crown":
        pts = [
            (int(s * 0.14), int(s * 0.74)),
            (int(s * 0.10), int(s * 0.34)),
            (int(s * 0.34), int(s * 0.52)),
            (cx, int(s * 0.22)),
            (int(s * 0.66), int(s * 0.52)),
            (int(s * 0.90), int(s * 0.34)),
            (int(s * 0.86), int(s * 0.74)),
        ]
        p.draw.polygon(surf, col, pts)
        p.draw.rect(surf, col, p.Rect(int(s * 0.14), int(s * 0.78), int(s * 0.72), int(s * 0.10)), border_radius=3)
        for px, py in [(int(s * 0.10), int(s * 0.30)), (cx, int(s * 0.18)), (int(s * 0.90), int(s * 0.30))]:
            p.draw.circle(surf, col, (px, py), max(2, s // 14))

    elif name == "play":
        pts = [
            (int(s * 0.28), int(s * 0.18)),
            (int(s * 0.82), cy),
            (int(s * 0.28), int(s * 0.82)),
        ]
        p.draw.polygon(surf, col, pts)

    elif name == "trophy":
        # Cup body
        p.draw.rect(surf, col, p.Rect(int(s * 0.26), int(s * 0.18), int(s * 0.48), int(s * 0.38)), border_bottom_left_radius=s // 4, border_bottom_right_radius=s // 4)
        # Handles
        p.draw.arc(surf, col, p.Rect(int(s * 0.12), int(s * 0.22), int(s * 0.22), int(s * 0.26)), math.pi * 0.5, math.pi * 1.5, lw)
        p.draw.arc(surf, col, p.Rect(int(s * 0.66), int(s * 0.22), int(s * 0.22), int(s * 0.26)), -math.pi * 0.5, math.pi * 0.5, lw)
        # Stem & base
        p.draw.rect(surf, col, p.Rect(int(s * 0.44), int(s * 0.54), int(s * 0.12), int(s * 0.20)))
        p.draw.rect(surf, col, p.Rect(int(s * 0.28), int(s * 0.74), int(s * 0.44), int(s * 0.10)), border_radius=3)

    elif name == "book":
        p.draw.rect(surf, col, p.Rect(int(s * 0.16), int(s * 0.20), int(s * 0.32), int(s * 0.60)), lw, border_radius=3)
        p.draw.rect(surf, col, p.Rect(int(s * 0.52), int(s * 0.20), int(s * 0.32), int(s * 0.60)), lw, border_radius=3)

    elif name == "exit":
        p.draw.lines(surf, col, False, [(int(s * 0.55), int(s * 0.20)), (int(s * 0.22), int(s * 0.20)), (int(s * 0.22), int(s * 0.80)), (int(s * 0.55), int(s * 0.80))], lw)
        p.draw.line(surf, col, (int(s * 0.44), cy), (int(s * 0.84), cy), lw)
        p.draw.lines(surf, col, False, [(int(s * 0.68), int(s * 0.34)), (int(s * 0.84), cy), (int(s * 0.68), int(s * 0.66))], lw)

    elif name == "flip":
        # Up-down opposing arrows
        p.draw.line(surf, col, (int(s * 0.34), int(s * 0.22)), (int(s * 0.34), int(s * 0.78)), lw)
        p.draw.lines(surf, col, False, [(int(s * 0.18), int(s * 0.38)), (int(s * 0.34), int(s * 0.22)), (int(s * 0.50), int(s * 0.38))], lw)
        p.draw.line(surf, col, (int(s * 0.66), int(s * 0.22)), (int(s * 0.66), int(s * 0.78)), lw)
        p.draw.lines(surf, col, False, [(int(s * 0.50), int(s * 0.62)), (int(s * 0.66), int(s * 0.78)), (int(s * 0.82), int(s * 0.62))], lw)

    elif name == "hint":
        # Lightbulb
        p.draw.circle(surf, col, (cx, int(s * 0.40)), int(s * 0.24), lw)
        p.draw.line(surf, col, (int(s * 0.38), int(s * 0.68)), (int(s * 0.62), int(s * 0.68)), lw)
        p.draw.line(surf, col, (int(s * 0.42), int(s * 0.80)), (int(s * 0.58), int(s * 0.80)), lw)

    elif name == "undo":
        p.draw.arc(surf, col, p.Rect(int(s * 0.24), int(s * 0.30), int(s * 0.56), int(s * 0.48)), -math.pi * 0.5, math.pi * 0.75, lw)
        p.draw.lines(surf, col, False, [(int(s * 0.36), int(s * 0.18)), (int(s * 0.20), int(s * 0.36)), (int(s * 0.40), int(s * 0.46))], lw)

    elif name == "restart":
        p.draw.arc(surf, col, p.Rect(int(s * 0.20), int(s * 0.20), int(s * 0.60), int(s * 0.60)), math.pi * 0.25, math.pi * 1.9, lw)
        p.draw.polygon(surf, col, [(int(s * 0.78), int(s * 0.16)), (int(s * 0.82), int(s * 0.40)), (int(s * 0.60), int(s * 0.36))])

    elif name == "pgn":
        p.draw.rect(surf, col, p.Rect(int(s * 0.22), int(s * 0.16), int(s * 0.56), int(s * 0.68)), lw, border_radius=4)
        p.draw.line(surf, col, (int(s * 0.34), int(s * 0.38)), (int(s * 0.66), int(s * 0.38)), lw)
        p.draw.line(surf, col, (int(s * 0.34), int(s * 0.54)), (int(s * 0.66), int(s * 0.54)), lw)
        p.draw.line(surf, col, (int(s * 0.34), int(s * 0.70)), (int(s * 0.54), int(s * 0.70)), lw)

    elif name == "menu":
        for yf in (0.28, 0.50, 0.72):
            p.draw.line(surf, col, (int(s * 0.20), int(s * yf)), (int(s * 0.80), int(s * yf)), lw)

    elif name == "sound_on":
        pts = [(int(s * 0.16), int(s * 0.38)), (int(s * 0.34), int(s * 0.38)), (int(s * 0.54), int(s * 0.22)), (int(s * 0.54), int(s * 0.78)), (int(s * 0.34), int(s * 0.62)), (int(s * 0.16), int(s * 0.62))]
        p.draw.polygon(surf, col, pts)
        p.draw.arc(surf, col, p.Rect(int(s * 0.50), int(s * 0.32), int(s * 0.22), int(s * 0.36)), -math.pi * 0.4, math.pi * 0.4, lw)
        p.draw.arc(surf, col, p.Rect(int(s * 0.54), int(s * 0.20), int(s * 0.32), int(s * 0.60)), -math.pi * 0.4, math.pi * 0.4, lw)

    elif name == "sound_off":
        pts = [(int(s * 0.16), int(s * 0.38)), (int(s * 0.34), int(s * 0.38)), (int(s * 0.52), int(s * 0.22)), (int(s * 0.52), int(s * 0.78)), (int(s * 0.34), int(s * 0.62)), (int(s * 0.16), int(s * 0.62))]
        p.draw.polygon(surf, col, pts)
        p.draw.line(surf, col, (int(s * 0.62), int(s * 0.36)), (int(s * 0.86), int(s * 0.64)), lw)
        p.draw.line(surf, col, (int(s * 0.86), int(s * 0.36)), (int(s * 0.62), int(s * 0.64)), lw)

    elif name == "palette":
        half = int(s * 0.32)
        p.draw.rect(surf, col, p.Rect(int(s * 0.16), int(s * 0.16), half, half), border_radius=2)
        p.draw.rect(surf, col, p.Rect(int(s * 0.52), int(s * 0.52), half, half), border_radius=2)
        p.draw.rect(surf, col, p.Rect(int(s * 0.52), int(s * 0.16), half, half), lw, border_radius=2)
        p.draw.rect(surf, col, p.Rect(int(s * 0.16), int(s * 0.52), half, half), lw, border_radius=2)

    elif name == "user":
        p.draw.circle(surf, col, (cx, int(s * 0.34)), int(s * 0.18))
        p.draw.arc(surf, col, p.Rect(int(s * 0.18), int(s * 0.56), int(s * 0.64), int(s * 0.44)), 0, math.pi, lw + 2)

    elif name == "robot":
        p.draw.rect(surf, col, p.Rect(int(s * 0.20), int(s * 0.30), int(s * 0.60), int(s * 0.48)), lw, border_radius=6)
        p.draw.line(surf, col, (cx, int(s * 0.14)), (cx, int(s * 0.30)), lw)
        p.draw.circle(surf, col, (cx, int(s * 0.14)), max(2, s // 14))
        p.draw.circle(surf, col, (int(s * 0.38), int(s * 0.52)), max(2, s // 13))
        p.draw.circle(surf, col, (int(s * 0.62), int(s * 0.52)), max(2, s // 13))

    elif name == "eye":
        p.draw.ellipse(surf, col, p.Rect(int(s * 0.12), int(s * 0.30), int(s * 0.76), int(s * 0.40)), lw)
        p.draw.circle(surf, col, (cx, cy), int(s * 0.11))

    elif name == "step_first":
        p.draw.line(surf, col, (int(s * 0.24), int(s * 0.26)), (int(s * 0.24), int(s * 0.74)), lw)
        p.draw.polygon(surf, col, [(int(s * 0.74), int(s * 0.24)), (int(s * 0.36), cy), (int(s * 0.74), int(s * 0.76))])

    elif name == "step_prev":
        p.draw.polygon(surf, col, [(int(s * 0.68), int(s * 0.24)), (int(s * 0.28), cy), (int(s * 0.68), int(s * 0.76))])

    elif name == "step_next":
        p.draw.polygon(surf, col, [(int(s * 0.32), int(s * 0.24)), (int(s * 0.72), cy), (int(s * 0.32), int(s * 0.76))])

    elif name == "step_last":
        p.draw.polygon(surf, col, [(int(s * 0.26), int(s * 0.24)), (int(s * 0.64), cy), (int(s * 0.26), int(s * 0.76))])
        p.draw.line(surf, col, (int(s * 0.76), int(s * 0.26)), (int(s * 0.76), int(s * 0.74)), lw)

    out = p.transform.smoothscale(surf, (size, size))
    _ICON_CACHE[key] = out
    return out


def clear_icon_cache():
    _ICON_CACHE.clear()
