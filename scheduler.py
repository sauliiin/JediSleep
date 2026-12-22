"""Cálculo em horário local e acesso aos timers de sistema do JediSleep."""
from dataclasses import dataclass
from datetime import datetime, timedelta, time
import os
from pathlib import Path
import re
import subprocess

BASE = Path(__file__).resolve().parent
UNITS = ("jedisleep-suspend.timer", "jedisleep-wake.timer")


@dataclass(frozen=True)
class Plan:
    suspend: int = 0
    wake: int = 0

    @property
    def target(self):
        return self.suspend or self.wake


def number(value, maximum, field):
    if not re.fullmatch(r"[0-9]{1,2}", value) or int(value) > maximum:
        raise ValueError(f"{field} deve ficar entre 00 e {maximum}.")
    return int(value)


def next_time(after, fields):
    hour = number(fields[0], 23, "A hora")
    minute = number(fields[1], 59, "O minuto")
    today = datetime.fromtimestamp(after).date()
    for offset in (0, 1):
        local = datetime.combine(today + timedelta(days=offset), time(hour, minute))
        # Em mudanças de horário, considere as duas ocorrências de uma hora repetida.
        for fold in (0, 1):
            stamp = int(local.replace(fold=fold).timestamp())
            if stamp > after and datetime.fromtimestamp(stamp) == local:
                return stamp
    raise ValueError("Esse horário não existe na próxima data. Escolha outro.")


def calculate(now, *, delay=None, clock=None, wake=None):
    suspend = 0
    if delay is not None:
        hours = number(delay[0], 99, "A quantidade de horas")
        minutes = number(delay[1], 59, "A quantidade de minutos")
        if not (hours or minutes):
            raise ValueError("Escolha pelo menos 1 minuto para a contagem.")
        suspend = now + hours * 3600 + minutes * 60
    elif clock is not None:
        suspend = next_time(now, clock)
    if wake is None and not suspend:
        raise ValueError("Ative a suspensão ou o despertar.")
    alarm = next_time(suspend or now, wake) if wake else 0
    if alarm and suspend:
        local = datetime.fromtimestamp(suspend)
        if (local.hour, local.minute) == tuple(map(int, wake)):
            raise ValueError("Escolha horários diferentes para suspender e despertar.")
        if alarm - suspend < 60:
            raise ValueError("Deixe pelo menos 1 minuto entre a suspensão e o despertar.")
    return Plan(suspend, alarm)


def environment():
    env = os.environ.copy()
    # Os executáveis do sistema devem carregar suas próprias bibliotecas.
    for key in ("LD_LIBRARY_PATH", "LD_PRELOAD", "TCL_LIBRARY", "TK_LIBRARY", "PYTHONHOME"):
        env.pop(key, None)
    env["PATH"] = "/usr/bin:/bin"
    return env


def run(args, timeout=8, env=None):
    try:
        result = subprocess.run(args, env=env or environment(), stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Tempo esgotado. Confira o agendamento.") from None
    except OSError as error:
        raise RuntimeError(f"Não foi possível executar {args[0]}: {error.strerror}") from error
    if result.returncode:
        message = result.stderr.strip()
        if result.returncode == 126 or not message:
            message = "Autorização cancelada ou negada."
        raise RuntimeError(message)
    return result.stdout


def current():
    output = run(["/usr/bin/systemctl", "show", "--no-pager",
                  "--property=Id,ActiveState,SubState,Description,Transient,WakeSystem", *UNITS])
    timers = {}
    for block in output.strip().split("\n\n"):
        fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        unit = fields.get("Id")
        if unit not in UNITS:
            continue
        timers[unit] = 0
        if fields["ActiveState"] == "active" and fields["SubState"] == "waiting":
            match = re.fullmatch(r"JediSleep ([0-9]{1,11})", fields["Description"])
            if not match or fields["Transient"] != "yes" or (
                    unit == UNITS[1] and fields["WakeSystem"] != "yes"):
                raise RuntimeError(f"Temporizador desconhecido: {unit}.")
            timers[unit] = int(match[1])
    if len(timers) != 2:
        raise RuntimeError("Não foi possível consultar os temporizadores do systemd.")
    return Plan(*(timers[unit] for unit in UNITS))


def change(plan, cancel=False):
    if not plan.target or any(type(v) is not int or not 0 <= v < 10**11
                              for v in (plan.suspend, plan.wake)):
        raise ValueError("Agendamento inválido.")
    env = environment()
    # Uma autorização para o par. Nenhum campo da interface vira código de shell.
    script = (BASE / "timers.sh").read_text()
    command = ["/usr/bin/sh", "-eu", "-c", script, "JediSleep",
               "cancel" if cancel else "start", str(plan.suspend), str(plan.wake)]
    if os.geteuid() != 0:
        if Path("/usr/bin/sudo").is_file() and any(
                Path("/usr/bin", name).is_file() for name in ("kdialog", "zenity")):
            env["SUDO_ASKPASS"] = str(BASE / "askpass.sh")
            command = ["/usr/bin/sudo", "-A", "--", *command]
        else:
            command = ["/usr/bin/pkexec", "--disable-internal-agent", *command]
    run(command, timeout=180, env=env)
