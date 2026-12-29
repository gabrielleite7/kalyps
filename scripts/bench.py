#!/usr/bin/env python3
"""Mede o KALYPS neste computador, em dados temporários. Dura cerca de um minuto.

Uso: python3 scripts/bench.py   (a partir da raiz do repositório)
"""

import asyncio
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "backend")]
from live import HOOK, Service, Zsh  # noqa: E402

GOALS = {"hook_p95_ms": 10, "update_p95_ms": 300, "suggest_p95_ms": 50, "idle_cpu_pct": 1, "startup_ms": 3000}


def p95(values: list[float]) -> float:
    return round(statistics.quantiles(values, n=20)[18], 2)


def hook_cost(svc: Service, n: int = 300) -> float:
    """Tempo de preexec + precmd dentro do ZSH, com sessão ativa e o serviço recebendo."""
    script = f"""
zmodload zsh/datetime; . {HOOK}
for i in {{1..{n}}}; do
  a=$EPOCHREALTIME
  for f in $preexec_functions; do $f "grep -r alvo$i /etc/hosts" "" "grep -r alvo$i /etc/hosts"; done
  true
  for f in $precmd_functions; do $f; done
  b=$EPOCHREALTIME
  print -- $(( (b - a) * 1000 ))
  sleep 0.01
done"""
    out = subprocess.run(["zsh", "-fic", script], env=svc.env, capture_output=True, text=True, timeout=60).stdout.split()
    times = [float(x) for x in out if x.replace(".", "", 1).isdigit()]
    if len(times) < n:
        raise RuntimeError(f"só {len(times)} medições do hook")
    return p95(times)


async def update_latency(svc: Service, z: Zsh, n: int = 40) -> float:
    """Do Enter no terminal à chegada do evento no WebSocket que alimenta o dashboard."""
    from websockets.asyncio.client import connect

    times = []
    async with connect(f"ws://127.0.0.1:{svc.env['KALYPS_PORT']}/ws") as ws:
        await ws.send((Path(svc.env["KALYPS_DATA"]) / "token").read_text().strip())
        await ws.recv()
        for i in range(n):
            start = time.perf_counter()
            z.raw(f"true medida{i}\r")
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), 5))
                if m["type"] == "evento" and f"medida{i}" in m["event"]["command"]:
                    break
            times.append((time.perf_counter() - start) * 1000)
            await asyncio.sleep(0.05)
    return p95(times)


def suggest_latency(svc: Service, n: int = 200) -> float:
    import socket

    times = []
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(str(Path(svc.env["KALYPS_RUNTIME"]) / "observer.sock"))
        for i in range(n):
            start = time.perf_counter()
            s.sendall(f"S\x1f/tmp\x1f{('nmap -s', 'grep -', 'chmod ', 'tar -x')[i % 4]}\x1e".encode())
            s.recv(4096)
            times.append((time.perf_counter() - start) * 1000)
    return p95(times)


def cpu_seconds(pid: int) -> float:
    f = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="kalyps-bench-") as tmp:
        svc = Service(Path(tmp))
        start = time.perf_counter()
        svc.start()
        result: dict[str, float] = {"startup_ms": round((time.perf_counter() - start) * 1000)}
        try:
            svc.cli("sessao", "iniciar", "medição")
            z = Zsh(svc)
            result["hook_p95_ms"] = hook_cost(svc)
            received = svc.api("GET", "/status")["session"]["events"]
            if received < 300:  # um hook que não entrega também seria rápido
                raise RuntimeError(f"o serviço recebeu só {received} de 300 comandos")
            result["update_p95_ms"] = asyncio.run(update_latency(svc, z))
            result["suggest_p95_ms"] = suggest_latency(svc)
            z.close()
            time.sleep(2)
            assert svc.proc
            before = cpu_seconds(svc.proc.pid)
            time.sleep(15)
            result["idle_cpu_pct"] = round((cpu_seconds(svc.proc.pid) - before) / 15 * 100, 2)
            status = Path(f"/proc/{svc.proc.pid}/status").read_text()
            result["service_memory_mb"] = round(int(status.split("VmRSS:")[1].split()[0]) / 1024)
        finally:
            svc.stop()
    cpu = next((x.split(":")[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("model name")), platform.machine())
    print(f"{cpu}, Python {platform.python_version()}")
    failed = False
    for key, value in result.items():
        goal = GOALS.get(key)
        ok = goal is None or value <= goal
        failed |= not ok
        print(f"  {key:<20}{value:>8}" + ("" if goal is None else f"   meta {goal}   {'ok' if ok else 'ACIMA DA META'}"))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
