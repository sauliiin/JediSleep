"""Teste opcional com timers do usuário e uma ação inofensiva."""
from pathlib import Path
import os
import subprocess
import tempfile
from time import time, sleep
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scheduler

with tempfile.TemporaryDirectory() as temp:
    prefix = f"jedisleep-test-{os.getpid()}-"
    marker = f"{temp}/fired"
    source = (scheduler.BASE / "timers.sh").read_text()
    assert source.count("/usr/bin/systemctl suspend") == 1
    script = (source.replace("/usr/bin/systemctl suspend", "/usr/bin/touch " + marker)
              .replace("jedisleep-", prefix)
              .replace("/run/jedisleep.lock", f"{temp}/lock")
              .replace("systemd-run ", "systemd-run --user ")
              .replace("systemctl ", "systemctl --user ")
              .replace("WakeSystem=yes", "WakeSystem=no"))
    assert "systemctl suspend" not in script
    assert os.geteuid() != 0

    def call(action, due, alarm):
        subprocess.run(["/usr/bin/sh", "-eu", "-c", script, "Test", action,
                        str(due), str(alarm)], check=True)

    def waiting(name):
        return subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               prefix + name + ".timer"]).returncode == 0

    due = int(time()) + 60
    try:
        call("start", due, due + 100)
        assert waiting("suspend") and waiting("wake")
        call("cancel", due, due + 100)
        assert not waiting("suspend") and not waiting("wake")
        due = int(time()) + 5
        call("start", due, due + 100)
        sleep(8)
        assert not waiting("suspend") and waiting("wake")
        assert Path(marker).exists()
        print("OK: criação, cancelamento e disparo simulado")
    finally:
        for kind in ("suspend", "wake"):
            if waiting(kind):
                subprocess.run(["systemctl", "--user", "stop", prefix+kind+".timer"], check=True)
