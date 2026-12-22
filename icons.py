"""Icones vetoriais do JediSender, desenhados em tempo de execucao com Pillow.

Cada icone e descrito num grid 24x24 (mesmo estilo de traco dos icones
"outline" modernos), renderizado em 4x e reduzido com LANCZOS para ficar
suave em qualquer escala. Assim nao dependemos de fontes de icone nem de
arquivos extras no build (PyInstaller/AppImage).
"""
from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw

SUPERSAMPLE = 4


def _hex_to_rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16), alpha


class _Pen:
    def __init__(self, size: int, color: str, stroke: float):
        self.px = size * SUPERSAMPLE
        self.k = self.px / 24.0
        self.color = _hex_to_rgba(color)
        self.w = max(1, round(stroke * self.k))
        self.img = Image.new("RGBA", (self.px, self.px), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, x: float, y: float) -> tuple[float, float]:
        return x * self.k, y * self.k

    def _cap(self, x: float, y: float) -> None:
        r = self.w / 2
        cx, cy = self.p(x, y)
        self.d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=self.color)

    def line(self, *pts: float) -> None:
        coords = [self.p(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]
        self.d.line(coords, fill=self.color, width=self.w, joint="curve")
        for i in range(0, len(pts), 2):
            self._cap(pts[i], pts[i + 1])

    def rect(self, x0, y0, x1, y1, r=2.0, fill=False) -> None:
        box = (*self.p(x0, y0), *self.p(x1, y1))
        if fill:
            self.d.rounded_rectangle(box, radius=r * self.k, fill=self.color)
        else:
            self.d.rounded_rectangle(box, radius=r * self.k, outline=self.color, width=self.w)

    def circle(self, cx, cy, r, fill=False) -> None:
        box = (*self.p(cx - r, cy - r), *self.p(cx + r, cy + r))
        if fill:
            self.d.ellipse(box, fill=self.color)
        else:
            self.d.ellipse(box, outline=self.color, width=self.w)

    def arc(self, cx, cy, r, start, end) -> None:
        box = (*self.p(cx - r, cy - r), *self.p(cx + r, cy + r))
        self.d.arc(box, start, end, fill=self.color, width=self.w)

    def poly(self, *pts: float, fill=True) -> None:
        coords = [self.p(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)]
        if fill:
            self.d.polygon(coords, fill=self.color)
        else:
            self.d.line(coords + [coords[0]], fill=self.color, width=self.w, joint="curve")

    def image(self, size: int) -> Image.Image:
        return self.img.resize((size, size), Image.LANCZOS)

def _clock(p: _Pen):
    p.circle(12, 12, 9.5)
    p.line(12, 7, 12, 12, 15.5, 14)


def _x(p: _Pen):
    p.line(6, 6, 18, 18)
    p.line(18, 6, 6, 18)


def _check_mark(p: _Pen):
    p.line(5, 12.5, 10, 17.5, 19.5, 7)



def _moon(p):
    p.arc(12, 12, 9.5, 17, 255)
    p.arc(18, 6, 9, 71, 197)


def _sun(p):
    import math
    p.circle(12, 12, 4.6)
    for i in range(8):
        x, y = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
        p.line(12 + x*8, 12 + y*8, 12 + x*10, 12 + y*10)


def _plus(p):
    p.line(5, 12, 19, 12)
    p.line(12, 5, 12, 19)


def _minus(p):
    p.line(5, 12, 19, 12)


ICONS = {"moon": _moon, "sun": _sun, "clock": _clock, "check_mark": _check_mark,
         "plus": _plus, "minus": _minus, "x": _x}


@lru_cache(maxsize=256)
def render_icon(name: str, size: int, color: str, stroke: float = 1.8) -> Image.Image:
    """Retorna um PIL.Image RGBA do icone (cache por nome/tamanho/cor)."""
    # Renderiza em 2x o tamanho logico: o CTkImage escolhe a versao certa
    # conforme o fator de escala (HiDPI) e reduz quando precisa.
    pen = _Pen(size * 2, color, stroke)
    ICONS[name](pen)
    return pen.image(size * 2)
