"""Aislar la lectura nativa de USS del editor y de la sonda de RSS."""

from pathlib import Path
import subprocess
import sys

MISSING = ("access_denied", "timeout")


def measure(processes, denied):
    try:
        return sum(process.memory_full_info().uss for process in processes) // 1024
    except denied:
        return "access_denied"


def bounded(processes):
    command = [sys.executable, str(Path(__file__).resolve()), *(str(p.pid) for p in processes)]
    try:
        value = subprocess.check_output(command, timeout=8, text=True).strip()
    except subprocess.TimeoutExpired:
        return "timeout"
    if value == "access_denied":
        return value
    if not value.isdecimal() or int(value) <= 0:
        raise ValueError("Respuesta de USS inválida")
    return int(value)


if __name__ == "__main__":
    import psutil

    print(measure((psutil.Process(int(pid)) for pid in sys.argv[1:]), psutil.AccessDenied))
