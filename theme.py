"""Componentes adaptados da interface do JediSender."""
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
import customtkinter as ctk


def fix_linux_font_dpi(root: tk.Misc) -> float:
    """Alinha o 'tk scaling' ao DPI que o Xft/fontconfig realmente usa.

    O CustomTkinter desenha os cantos arredondados com glifos de circulo de uma
    fonte propria, em tamanho de PIXELS. No Linux o Tk converte pixels -> pontos
    com o seu 'tk scaling' (normalmente 96 dpi), mas o Xft renderiza com o
    Xft.dpi do desktop (KDE/GNOME costumam usar 110, 120...). Com DPIs
    diferentes o circulo sai maior que o previsto, e recortado vira um canto
    chanfrado/octogonal; o texto tambem sai inflado.

    Mede o glifo no Tk e compara com o tamanho exato lido pelo Pillow. Corrige o
    'tk scaling' e devolve o fator do DPI do desktop (ex.: 110/96), que vira a
    escala da interface. Se der errado, cai para circulos de canvas (sem
    antialias, mas redondos).
    """
    try:
        from PIL import ImageFont

        font_path = Path(ctk.__file__).resolve().parent / "assets" / "fonts" / "CustomTkinter_shapes_font.otf"
        asc, desc = ImageFont.truetype(str(font_path), 200).getmetrics()
        metrics = tkfont.Font(root=root, family="CustomTkinter_shapes_font", size=-200).metrics()
        ratio = (metrics["ascent"] + metrics["descent"]) / float(asc + desc)
        if not 0.5 < ratio < 3.0:
            raise ValueError(ratio)
        if abs(ratio - 1.0) > 0.02:
            current = float(root.tk.call("tk", "scaling"))
            root.tk.call("tk", "scaling", current * ratio)
        return ratio
    except Exception:
        ctk.DrawEngine.preferred_drawing_method = "circle_shapes"
        return 1.0


class C:
    """Paleta no estilo Material 3 (tema escuro), semente no azul do sabre."""

    BG = "#111418"
    SURFACE_LOW = "#171A1E"
    SURFACE = "#1D2024"
    SURFACE_HIGH = "#272A2F"
    SURFACE_HIGHEST = "#32353A"
    HOVER = "#23272C"
    TEXT = "#E1E2E8"
    TEXT_2 = "#C3C7CF"
    MUTED = "#8D9199"
    OUTLINE_VAR = "#43474E"
    PRIMARY = "#A0CAFD"
    PRIMARY_HOVER = "#B6D6FF"
    ON_PRIMARY = "#003258"
    PRIMARY_CONTAINER = "#1C4772"
    ON_PRIMARY_CONTAINER = "#D1E4FF"
    SECONDARY_CONTAINER = "#3B4858"
    SECONDARY_CONTAINER_HOVER = "#475668"
    ON_SECONDARY_CONTAINER = "#D7E3F7"
    TEXT_BTN_HOVER = "#1F2B38"
    SUCCESS = "#8BD5A0"
    SUCCESS_CONTAINER = "#1D4A2C"
    ON_SUCCESS_CONTAINER = "#B5F1C5"
    WARNING = "#EFC56E"
    WARNING_CONTAINER = "#4D3B0C"
    ON_WARNING_CONTAINER = "#FFDFA0"
    ERROR = "#FFB4AB"
    ERROR_CONTAINER = "#5C1D1B"
    ERROR_CONTAINER_HOVER = "#702522"
    ON_ERROR_CONTAINER = "#FFDAD6"
    SCRIM = "#090B0D"
    LOG_BG = "#171A1E"


# estilo -> (cor do container, cor forte / texto)
TONES = {
    "idle": (C.PRIMARY_CONTAINER, C.ON_PRIMARY_CONTAINER),
    "busy": (C.WARNING_CONTAINER, C.ON_WARNING_CONTAINER),
    "running": (C.PRIMARY_CONTAINER, C.ON_PRIMARY_CONTAINER),
    "success": (C.SUCCESS_CONTAINER, C.ON_SUCCESS_CONTAINER),
    "error": (C.ERROR_CONTAINER, C.ON_ERROR_CONTAINER),
    "warning": (C.WARNING_CONTAINER, C.ON_WARNING_CONTAINER),
    "info": (C.PRIMARY_CONTAINER, C.ON_PRIMARY_CONTAINER),
    "neutral": (C.SECONDARY_CONTAINER, C.ON_SECONDARY_CONTAINER),
}

# Cor do "ponto" de status dentro dos selos.
TONE_DOTS = {
    "idle": C.PRIMARY, "busy": C.WARNING, "running": C.PRIMARY, "success": C.SUCCESS,
    "error": C.ERROR, "warning": C.WARNING, "info": C.PRIMARY, "neutral": C.MUTED,
}


class SegmentedControl(ctk.CTkFrame):
    """Botao segmentado no estilo Material 3 (pilula com contorno)."""

    def __init__(self, app, parent, values, variable: tk.StringVar, command=None):
        super().__init__(parent, fg_color=C.SURFACE_HIGH, corner_radius=20, height=40)
        self.app = app
        self.variable = variable
        self.command = command
        self.enabled = True
        self.buttons: dict[str, ctk.CTkButton] = {}
        last = len(values) - 1
        for i, value in enumerate(values):
            btn = ctk.CTkButton(
                self, text=value, height=32, corner_radius=16, border_width=0, fg_color="transparent",
                hover_color=C.HOVER, text_color=C.TEXT_2, text_color_disabled=C.MUTED,
                font=app.font(13, "bold"), command=lambda v=value: self._on_click(v), width=20,
            )
            btn.grid(row=0, column=i, sticky="ew", padx=(4 if i == 0 else 1, 4 if i == last else 1), pady=4)
            self.grid_columnconfigure(i, weight=1, uniform="seg")
            self.buttons[value] = btn
        variable.trace_add("write", lambda *_: self._refresh())
        self._refresh()

    def _on_click(self, value: str) -> None:
        if not self.enabled or value == self.variable.get():
            return
        self.variable.set(value)
        if self.command:
            self.command(value)

    def _refresh(self) -> None:
        current = self.variable.get()
        for value, btn in self.buttons.items():
            if value == current:
                btn.configure(
                    fg_color=C.SECONDARY_CONTAINER if self.enabled else C.SURFACE_HIGHEST,
                    hover_color=C.SECONDARY_CONTAINER_HOVER if self.enabled else C.SURFACE_HIGHEST,
                    text_color=C.ON_SECONDARY_CONTAINER if self.enabled else C.MUTED,
                    image=self.app.icon("check_mark", 14, C.ON_SECONDARY_CONTAINER if self.enabled else C.MUTED),
                    compound="left")
            else:
                btn.configure(fg_color="transparent", hover_color=C.HOVER if self.enabled else C.SURFACE,
                              text_color=C.TEXT_2 if self.enabled else C.MUTED, image=None)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        self._refresh()


class Badge(ctk.CTkFrame):
    """Selo pequeno como os do LocalSend (IP, sistema, status)."""

    def __init__(self, app, parent, text: str = "", tone: str = "neutral", dot: bool = False):
        super().__init__(parent, corner_radius=8, fg_color=TONES[tone][0], height=26)
        self.app = app
        self.dot = None
        if dot:
            self.dot = ctk.CTkFrame(self, width=8, height=8, corner_radius=4, fg_color=TONE_DOTS[tone])
            self.dot.pack(side="left", padx=(10, 0))
        self.label = ctk.CTkLabel(self, text=text, font=app.font(12, "bold"), text_color=TONES[tone][1],
                                  height=24)
        self.label.pack(side="left", padx=(6 if dot else 10, 10), pady=1)

    def set(self, text: str, tone: str = "neutral") -> None:
        bg, fg = TONES.get(tone, TONES["neutral"])
        self.configure(fg_color=bg)
        self.label.configure(text=text, text_color=fg)
        if self.dot is not None:
            self.dot.configure(fg_color=TONE_DOTS.get(tone, C.MUTED))


