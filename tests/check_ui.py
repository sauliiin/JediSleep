"""Teste da janela em um display de testes, sem chamar comandos de energia."""
from pathlib import Path
import sys
from time import monotonic, sleep
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import JediSleep, ctk, scheduler, CLOCK, DELAY

state = scheduler.Plan()


def change(plan, cancel):
    global state
    state = scheduler.Plan() if cancel else plan


def wait_window(window):
    deadline = monotonic()+3
    while monotonic() < deadline:
        window.update()
        if window.ready and not window.busy:
            return
        sleep(.04)
    raise AssertionError("Janela não respondeu")


def screenshot(window, name):
    import subprocess
    for _ in range(12):
        window.update()
        sleep(.05)
    assert window.winfo_width() > 780
    window.update()
    subprocess.run(["import", "-window", "JediSleep", f"build/{name}.png"], check=True)


ctk.set_appearance_mode("Dark")
with patch.object(scheduler, "current", lambda: state), patch.object(scheduler, "change", change):
    app = JediSleep()
    wait_window(app)
    app.presets[2].invoke()
    assert app.sleep.get() == ("01", "00")
    app.selector.buttons[CLOCK].invoke()
    app.wake_switch.toggle()
    app.sleep.set(23, 55)
    app.wake.set(7, 15)
    screenshot(app, "fixed")
    app.action.invoke()
    wait_window(app)
    assert app.active.suspend and app.active.wake
    screenshot(app, "active")
    app.action.invoke()
    wait_window(app)
    assert not app.active.target
    assert app.mode.get() == CLOCK and app.sleep.get() == ("23", "55")
    app.selector.buttons[DELAY].invoke()
    assert app.sleep.get() == ("01", "00")
    app.action.invoke()
    wait_window(app)
    assert app.active.suspend
    app.action.invoke()
    wait_window(app)
    assert app.mode.get() == DELAY and app.sleep.get() == ("01", "00")
    app.sleep.set(0, 0)
    assert app.action.cget("state") == "disabled"
    app.sleep_switch.toggle()
    app.action.invoke()
    wait_window(app)
    assert app.active.wake and not app.active.suspend
    app.action.invoke()
    wait_window(app)
    app.destroy()
    print("OK: modos, prévia, validação, agendamento e cancelamento")
