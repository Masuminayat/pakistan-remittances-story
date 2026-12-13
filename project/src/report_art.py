"""Background pictures of the report pages ("Emerald & Gold"): sidebar, page pill, gold icons, white cards, gold bars.

One picture per page, drawn with plain shapes (no fonts, so every computer draws the same), at twice the page size for sharp edges.
All text and all data stay in native Power BI visuals on top of the picture.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

from . import style
from .pbir import H, W

C = style.CHROME
OUT, AA = 2, 2                                   # output pixels per page pixel; extra oversampling for smooth edges
NAV_Y, NAV_H, N_NAV = 130, 270, 5                # the page navigator of report_pages.frame
BUTTONS = {"info": 688, "reset": 728}            # vertical centres of the sidebar buttons
RAIL = 236


class Pen:
    """ImageDraw in page coordinates."""

    def __init__(self, colour: str, size=(W, H)):
        self.k = OUT * AA
        self.im = Image.new("RGB", (size[0] * self.k, size[1] * self.k), colour)
        self.d = ImageDraw.Draw(self.im)

    def s(self, *v):
        return [round(x * self.k) for x in v]

    def box(self, x, y, w, h, fill, radius=0.0, line=None, width=1.0):
        self.d.rounded_rectangle(self.s(x, y, x + w, y + h), self.s(radius)[0], fill=fill, outline=line, width=self.s(width)[0])

    def line(self, pts, width=1.7, fill=C["gold"]):
        self.d.line([tuple(self.s(*p)) for p in pts], fill=fill, width=self.s(width)[0], joint="curve")

    def ring(self, x, y, r, width=1.6, fill=None, line=C["gold"]):
        self.d.ellipse(self.s(x - r, y - r, x + r, y + r), fill=fill, outline=line, width=self.s(width)[0])

    def save(self, path: Path):
        size = (self.im.width // AA, self.im.height // AA)
        self.im.resize(size, Image.Resampling.BOX).save(path, optimize=True)


def icon(p: Pen, kind: str, x: float, y: float) -> None:
    """One gold icon, about 16 px wide, centred at (x, y)."""
    g = C["gold"]
    if kind == "overview":                                                     # half-filled square
        p.box(x - 7, y - 7, 14, 14, None, 1.5, g, 1.6)
        p.box(x - 7, y - 7, 7, 14, g, 1.5)
    elif kind == "corridors":                                                  # two arrows
        for dy, s in ((-3.5, 1), (3.5, -1)):
            p.line([(x - 8, y + dy), (x + 8, y + dy)])
            p.line([(x + s * 4.5, y + dy - 3), (x + s * 8, y + dy), (x + s * 4.5, y + dy + 3)])
    elif kind == "drivers":                                                    # wave
        p.line([(x - 8 + 16 * t / 40, y - 5 * math.sin(2 * math.pi * t / 40)) for t in range(41)], 2.0)
    elif kind == "outlook":                                                    # target
        p.ring(x, y, 7.5)
        p.ring(x, y, 3.2)
    elif kind == "health":                                                     # rising arrow
        p.line([(x - 6, y + 6), (x + 6, y - 6)], 1.9)
        p.line([(x - 2.5, y - 6), (x + 6, y - 6), (x + 6, y + 2.5)], 1.9)
    elif kind == "info":
        p.ring(x, y, 8)
        p.box(x - 1.1, y - 1.6, 2.2, 6, g)
        p.ring(x, y - 4.1, 1.3, fill=g)
    elif kind == "reset":                                                      # open circle with an arrow head
        pts = [(x + 6.5 * math.cos(a), y + 6.5 * math.sin(a)) for a in (math.radians(d) for d in range(-40, 261, 10))]
        p.line(pts, 1.8)
        ex, ey = pts[0]
        p.line([(ex - 5, ey), (ex + 0.6, ey + 0.4), (ex + 0.9, ey - 5.2)], 1.8)
    elif kind == "back":
        p.line([(x + 7, y), (x - 7, y)], 1.9)
        p.line([(x - 1.5, y - 5.5), (x - 7, y), (x - 1.5, y + 5.5)], 1.9)


def draw(page: dict, order: list[str], path: Path) -> None:
    """Write the background picture of one page."""
    p = Pen(C["page"])
    p.box(0, 0, RAIL, H, C["sidebar"])
    p.box(18, 108, 44, 3, C["gold"])
    cell = NAV_H / N_NAV
    for i, n in enumerate(order):
        y = NAV_Y + i * cell
        if n == page["name"]:
            p.box(18, y + 3, RAIL - 26, cell - 6, C["selected"], 10)
        icon(p, n, 40, y + cell / 2)
    if page["name"] in order:
        for k, y in BUTTONS.items():
            icon(p, k, 40, y)
    else:
        icon(p, "back", 40, BUTTONS["reset"])
    for x, y, w, h in page.get("cards", []):
        p.box(x, y + 1.5, w, h, "#ece9e0", 14)                                  # very light shadow
        p.box(x, y, w, h, C["card"], 14, C["border"], 1)
    for x, y, w, h in page.get("tiles", []):
        p.box(x, y, w, h, C["sidebar"], 12)
    for x, y, h in page.get("gold", []):
        p.box(x, y, 3, h, C["gold"])
    for x, y, w in page.get("rules", []):
        p.box(x, y, w, 1, C["border"])
    p.save(path)
