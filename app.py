"""JediSleep — agendador de energia para Linux."""
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import time, monotonic
import tkinter as tk
from tkinter import font as tkfont, messagebox

import customtkinter as ctk
from PIL import Image

import scheduler
from icons import render_icon
from theme import Badge, C, SegmentedControl, fix_linux_font_dpi

ASSETS = Path(__file__).resolve().parent / "assets"
DELAY, CLOCK = "Contagem regressiva", "Horário fixo"


def formatted(stamp, now):
    if not stamp:
        return "Desativado"
    dt = datetime.fromtimestamp(stamp)
    days = (dt.date() - datetime.fromtimestamp(now).date()).days
    date = {0: "Hoje", 1: "Amanhã"}.get(days, dt.strftime("%d/%m"))
    return f"{date}, {dt:%H:%M}"


class TimeFields(ctk.CTkFrame):
    def __init__(self, app, parent, values):
        super().__init__(parent, fg_color="transparent")
        self.values = values
        self.controls = []
        self.max_hour = 23
        validate = (self.register(lambda s: not s or (s.isascii() and s.isdigit() and len(s) <= 2)), "%P")
        for index, caption in enumerate(("Horas", "Minutos")):
            self.grid_columnconfigure(index * 2, weight=1, uniform="field")
            col = ctk.CTkFrame(self, fg_color="transparent")
            col.grid(row=0, column=index*2, sticky="ew")
            app.label(col, caption, 12, C.TEXT_2).pack(pady=(0, 5))
            block = ctk.CTkFrame(col, fg_color=C.SURFACE_HIGH, corner_radius=14)
            block.pack(fill="x")
            block.grid_columnconfigure(1, weight=1)
            for pos, icon, delta in ((0, "minus", -1), (2, "plus", 1)):
                step = ctk.CTkButton(block, text="", image=app.icon(icon, 17, C.PRIMARY),
                                     width=34, height=34, corner_radius=17, fg_color="transparent",
                                     hover_color=C.SECONDARY_CONTAINER,
                                     command=lambda i=index, d=delta: self.step(i, d))
                step.grid(row=0, column=pos, padx=6)
                self.controls.append(step)
            field = ctk.CTkEntry(block, textvariable=values[index], width=60, height=54, border_width=0,
                                 corner_radius=0, fg_color=C.SURFACE_HIGH, text_color=C.TEXT,
                                 justify="center", validate="key", validatecommand=validate,
                                 font=app.font(30, "bold"))
            field.grid(row=0, column=1, sticky="ew", pady=3)
            field.bind("<FocusIn>", lambda e: e.widget.selection_range(0, "end"))
            field.bind("<ButtonRelease-1>", lambda e: e.widget.selection_range(0, "end"))
            field.bind("<FocusOut>", lambda e, i=index: self.pad(i))
            field.bind("<Up>", lambda e, i=index: self.step(i, 1))
            field.bind("<Down>", lambda e, i=index: self.step(i, -1))
            self.controls.append(field)
        app.label(self, ":", 26, C.MUTED, "bold").grid(row=0, column=1, padx=13, pady=(22, 0))

    def step(self, index, delta):
        if self.controls[0].cget("state") == "disabled":
            return
        limit = 60 if index else self.max_hour + 1
        value = (int(self.values[index].get() or 0) + delta) % limit
        self.values[index].set(f"{value:02}")

    def pad(self, index):
        value = self.values[index]
        value.set(value.get().zfill(2))

    def set(self, hour, minute):
        self.values[0].set(f"{hour:02}")
        self.values[1].set(f"{minute:02}")

    def get(self):
        return tuple(v.get() for v in self.values)

    def enable(self, enabled):
        for control in self.controls:
            control.configure(state="normal" if enabled else "disabled")
            if isinstance(control, ctk.CTkEntry):
                control.configure(text_color=C.TEXT if enabled else C.MUTED)


class JediSleep(ctk.CTk):
    def __init__(self):
        super().__init__(className="JediSleep")
        self.geometry("896x618")
        scale = fix_linux_font_dpi(self)
        scale = min(scale, self.winfo_screenwidth()/920, (self.winfo_screenheight()-70)/625)
        ctk.set_widget_scaling(scale)
        ctk.set_window_scaling(scale)
        self.title("JediSleep")
        self.configure(fg_color=C.BG)
        self.resizable(False, False)
        self.photo = tk.PhotoImage(file=str(ASSETS / "jedisleep.png"))
        self.iconphoto(True, self.photo)
        families = set(tkfont.families())
        self.family = next((f for f in ("Roboto", "Inter", "Noto Sans", "DejaVu Sans")
                            if f in families), "TkDefaultFont")
        self.draft = None
        self.active = scheduler.Plan()
        self.ready = False
        self.busy = False
        self.querying = False
        self.next_check = 0
        self.results = Queue()
        self.error = ""
        self.notice = ""
        self.mode = tk.StringVar(value=DELAY)
        self.sleep_on = tk.BooleanVar(value=True)
        self.wake_on = tk.BooleanVar(value=False)
        self.saved = {DELAY: (0, 30), CLOCK: (23, 0)}
        self.build()
        for variable in (*self.sleep.values, *self.wake.values):
            variable.trace_add("write", self.edited)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.controls()
        self.tick()

    @lru_cache(maxsize=64)
    def font(self, size, weight="normal"):
        return ctk.CTkFont(family=self.family, size=size, weight=weight)

    @lru_cache(maxsize=64)
    def icon(self, name, size, color):
        return ctk.CTkImage(dark_image=render_icon(name, size, color), size=(size, size))

    def label(self, parent, text, size=14, color=C.TEXT, weight="normal", **kwargs):
        return ctk.CTkLabel(parent, text=text, text_color=color, font=self.font(size, weight),
                            height=size+5, **kwargs)

    def card(self, parent, title, icon, variable, color):
        frame = ctk.CTkFrame(parent, fg_color=C.SURFACE, corner_radius=18)
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(19, 0))
        self.label(head, "  "+title, 18, C.TEXT, "bold", image=self.icon(icon, 23, color),
                   compound="left").pack(side="left")
        switch = ctk.CTkSwitch(head, text="", width=44, switch_width=44, switch_height=24,
                               variable=variable, progress_color=C.PRIMARY, fg_color=C.OUTLINE_VAR,
                               button_color=C.BG, button_hover_color=C.ON_PRIMARY, command=self.toggle)
        switch.pack(side="right")
        return frame, switch

    def build(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=27, pady=(22, 20))
        logo = ctk.CTkImage(dark_image=Image.open(ASSETS / "jedisleep.png"), size=(42, 42))
        self.label(header, "  JediSleep", 23, C.TEXT, "bold", image=logo, compound="left").pack(side="left")
        self.badge = Badge(self, header, dot=True)
        self.badge.pack(side="left", padx=15)
        self.local = self.label(header, "", 14, C.TEXT_2, image=self.icon("clock", 17, C.PRIMARY), compound="left")
        self.local.pack(side="right")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=(0, 25))
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True, padx=(0, 18))
        top, self.sleep_switch = self.card(left, "Suspender", "moon", self.sleep_on, C.PRIMARY)
        top.pack(fill="both", expand=True, pady=(0, 16))
        self.selector = SegmentedControl(self, top, [DELAY, CLOCK], self.mode, self.switch_mode)
        self.selector.pack(fill="x", padx=22, pady=(18, 14))
        self.sleep = TimeFields(self, top, (tk.StringVar(value="00"), tk.StringVar(value="30")))
        self.sleep.pack(fill="x", padx=22)
        self.presets = []
        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=19, pady=(18, 16))
        for index in range(4):
            row.grid_columnconfigure(index, weight=1, uniform="preset")
            btn = ctk.CTkButton(row, text="", width=50, height=34, corner_radius=17,
                                fg_color="transparent", border_width=1, border_color=C.OUTLINE_VAR,
                                hover_color=C.TEXT_BTN_HOVER, text_color=C.PRIMARY,
                                text_color_disabled=C.MUTED, font=self.font(13, "bold"))
            btn.grid(row=0, column=index, sticky="ew", padx=3)
            self.presets.append(btn)
        bottom, self.wake_switch = self.card(left, "Despertar", "sun", self.wake_on, C.WARNING)
        bottom.pack(fill="both", expand=True)
        self.wake = TimeFields(self, bottom, (tk.StringVar(value="07"), tk.StringVar(value="00")))
        self.wake.pack(fill="x", padx=22, pady=(12, 14))
        self.wake_note = self.label(bottom, "", 13, C.TEXT_2)
        self.wake_note.pack(anchor="w", padx=22, pady=(0, 14))
        self.build_preview(body)

    def build_preview(self, parent):
        panel = ctk.CTkFrame(parent, fg_color=C.SURFACE, width=376, corner_radius=18)
        panel.pack(side="right", fill="y")
        panel.pack_propagate(False)
        night = ctk.CTkImage(dark_image=Image.open(ASSETS / "night.png"), size=(356, 140))
        self.label(panel, "", image=night).pack(pady=(10, 18))
        self.caption = self.label(panel, "", 14, C.PRIMARY, "bold")
        self.caption.pack()
        self.countdown = self.label(panel, "", 46, C.TEXT, "bold")
        self.countdown.pack(pady=(1, 18))
        ctk.CTkFrame(panel, height=1, fg_color=C.OUTLINE_VAR).pack(fill="x", padx=24, pady=(0, 14))
        self.details = []
        for title, icon, color in (("Suspender", "moon", C.PRIMARY), ("Despertar", "sun", C.WARNING)):
            line = ctk.CTkFrame(panel, fg_color="transparent")
            line.pack(fill="x", padx=24, pady=7)
            self.label(line, "  "+title, 14, C.TEXT_2, image=self.icon(icon, 18, color),
                       compound="left").pack(side="left")
            value = self.label(line, "", 14, C.TEXT, "bold")
            value.pack(side="right")
            self.details.append(value)
        self.action = ctk.CTkButton(panel, height=50, corner_radius=25, font=self.font(15, "bold"),
                                    text="", command=self.submit, text_color_disabled=C.MUTED)
        self.action.pack(side="bottom", fill="x", padx=22, pady=(0, 22))
        self.message = self.label(panel, "", 13, C.TEXT_2, wraplength=320, justify="center")
        self.message.pack(expand=True)
        self.message.bind("<Button-1>", self.details_error)

    def toggle(self):
        self.edited()
        self.controls()

    def edited(self, *_):
        self.notice = ""
        if self.ready and not self.busy:
            self.error = ""
        self.render()

    def switch_mode(self, selected):
        previous = CLOCK if selected == DELAY else DELAY
        self.saved[previous] = tuple(int(v or 0) for v in self.sleep.get())
        self.sleep.set(*self.saved[selected])
        self.controls()

    def controls(self):
        editable = self.ready and not self.active.target and not self.busy
        for widget in (self.sleep_switch, self.wake_switch):
            widget.configure(state="normal" if editable else "disabled")
        enabled = editable and self.sleep_on.get()
        self.selector.set_enabled(enabled)
        self.sleep.enable(enabled)
        self.wake.enable(editable and self.wake_on.get())
        delay = self.mode.get() == DELAY
        self.sleep.max_hour = 99 if delay else 23
        presets = [(0, 15), (0, 30), (1, 0), (2, 0)] if delay else [(21, 0), (22, 0), (23, 0), (0, 0)]
        for btn, (hour, minute) in zip(self.presets, presets):
            label = (f"{hour} h" if hour else f"{minute} min") if delay else f"{hour:02}:00"
            btn.configure(text=label, state="normal" if enabled else "disabled",
                          command=lambda h=hour, m=minute: self.sleep.set(h, m))
        self.wake_note.configure(text="O despertar depende do suporte do hardware." if self.wake_on.get()
                                 else "Ative para acordar o computador automaticamente.")
        if self.busy:
            self.badge.set("Autorizando", "busy")
        elif self.active.target:
            self.badge.set("Agendado", "success")
        elif self.ready:
            self.badge.set("Prévia", "idle")
        else:
            self.badge.set("Sem conexão" if self.error else "Consultando", "neutral")
        self.render()

    def preview(self, now):
        return scheduler.calculate(now,
            delay=self.sleep.get() if self.sleep_on.get() and self.mode.get() == DELAY else None,
            clock=self.sleep.get() if self.sleep_on.get() and self.mode.get() == CLOCK else None,
            wake=self.wake.get() if self.wake_on.get() else None)

    def render(self):
        now = int(time())
        self.local.configure(text=f"  Hora local   {datetime.fromtimestamp(now):%H:%M:%S}")
        active = bool(self.active.target)
        validation = ""
        try:
            plan = self.active if active else self.preview(now)
        except ValueError as error:
            validation = str(error)
            plan = scheduler.Plan()
        self.caption.configure(text="Despertar em" if plan.wake and not plan.suspend else "Suspensão em")
        hours, rest = divmod(max(0, plan.target-now), 3600)
        self.countdown.configure(text=f"{hours:02}:{rest//60:02}:{rest%60:02}" if plan.target else "--:--:--")
        for label, stamp in zip(self.details, (plan.suspend, plan.wake)):
            label.configure(text=formatted(stamp, now) if not validation else "—",
                            text_color=C.TEXT if stamp else C.MUTED)
        hint = "Pode fechar a janela. O agendamento seguirá ativo." if active else (
            "O agendamento funciona mesmo com a janela fechada.")
        if self.busy:
            hint = "Aguardando autorização do sistema…"
        issue = self.error or validation
        if self.error and (len(issue) > 78 or "\n" in issue):
            issue = "A operação falhou. Clique aqui para ver os detalhes."
        self.message.configure(text=issue or self.notice or hint, text_color=C.ERROR if issue else C.TEXT_2,
                               cursor="hand2" if self.error else "")
        enabled = self.ready and not self.busy and plan.target > 0
        self.action.configure(text="Cancelar agendamento" if active else "Agendar",
                              state="normal" if enabled else "disabled",
                              fg_color=(C.ERROR_CONTAINER if active else C.PRIMARY) if enabled else C.SURFACE_HIGH,
                              text_color=C.ON_ERROR_CONTAINER if active else C.ON_PRIMARY,
                              hover_color=C.ERROR_CONTAINER_HOVER if active else C.PRIMARY_HOVER,
                              image=self.icon("x" if active else "clock", 19,
                                              (C.ERROR if active else C.ON_PRIMARY) if enabled else C.MUTED))

    def details_error(self, _):
        if self.error:
            messagebox.showerror("JediSleep", self.error, parent=self)

    def submit(self):
        if self.busy or not self.ready:
            return
        cancel = bool(self.active.target)
        try:
            plan = self.active if cancel else self.preview(int(time()))
        except ValueError:
            self.render()
            return
        self.busy = True
        self.error = self.notice = ""
        self.controls()
        self.worker(plan, cancel)

    def worker(self, plan=None, cancel=False):
        def task():
            error = ""
            if plan:
                try:
                    scheduler.change(plan, cancel)
                except Exception as exc:
                    error = str(exc)
            try:
                result = scheduler.current()
            except Exception as exc:
                result = None
                error = error or str(exc)
            self.results.put((plan, cancel, result, error))
        if not plan:
            self.querying = True
        Thread(target=task, daemon=True).start()

    def sync(self, request, cancel, result, error):
        if request:
            self.busy = False
        else:
            self.querying = False
            if self.busy:
                return
        if result is not None and result == self.active and self.ready and not request:
            return
        self.ready = result is not None
        if result is not None:
            if request and not error and result != (scheduler.Plan() if cancel else request):
                error = "O sistema não confirmou a alteração. Confira os horários."
            if result.target:
                if not self.active.target:
                    self.draft = (self.mode.get(), self.sleep_on.get(), self.wake_on.get(),
                                  self.sleep.get(), self.wake.get())
                self.mode.set(CLOCK)
                for var, fields, stamp in ((self.sleep_on, self.sleep, result.suspend),
                                           (self.wake_on, self.wake, result.wake)):
                    var.set(bool(stamp))
                    if stamp:
                        dt = datetime.fromtimestamp(stamp)
                        fields.set(dt.hour, dt.minute)
            elif self.active.target:
                if self.draft:
                    mode, suspend, wake, start, end = self.draft
                    self.mode.set(mode)
                    self.sleep_on.set(suspend)
                    self.wake_on.set(wake)
                    self.sleep.set(*(int(v or 0) for v in start))
                    self.wake.set(*(int(v or 0) for v in end))
                    self.draft = None
                self.notice = "Agendamento cancelado." if cancel else "Agendamento encerrado."
            self.active = result
        self.error = error
        self.controls()

    def tick(self):
        try:
            while True:
                self.sync(*self.results.get_nowait())
                self.next_check = monotonic() + 5
        except Empty:
            pass
        now = int(time())
        if getattr(self, "last", 0) != now:
            self.last = now
            self.render()
            if self.active.target and self.active.target <= now:
                self.next_check = 0
        if not self.busy and not self.querying and monotonic() >= self.next_check:
            self.worker()
        self.after(200, self.tick)

    def close(self):
        if self.busy:
            messagebox.showinfo("JediSleep", "Conclua ou cancele a autorização antes de sair.", parent=self)
        else:
            self.destroy()


if __name__ == "__main__":
    ctk.set_appearance_mode("Dark")
    JediSleep().mainloop()
