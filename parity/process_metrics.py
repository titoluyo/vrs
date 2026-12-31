"""Documento sintético y medidas del árbol de procesos para los ensayos de escritorio."""

import threading
from time import monotonic, sleep


def document(width, kib):
    pattern = "café e\u0301 東京 🌍 ".encode()
    repeats, padding = divmod(width - 9, len(pattern))
    suffix = pattern * repeats + b"." * padding + b"\r\n"
    count, tail = divmod(kib * 1024, width)
    return b"".join(f"{i:06} ".encode() + suffix for i in range(count)) + b"." * tail


class Tree:
    def __init__(self, pid, executor):
        import psutil

        self.ps = psutil
        self.parent = psutil.Process(pid)
        self.peak = 0
        self.count = 0
        self.max_gap = 0.0
        self.done = threading.Event()
        self.measurement = executor.submit(self.monitor)

    def stop(self):
        # Completar la lectura pendiente antes de cerrar el editor y devolver el pico.
        self.done.set()
        self.measurement.result()

    def read(self, metric):
        data = {}
        try:
            children = self.parent.children(recursive=True)
        except self.ps.NoSuchProcess:
            return data
        for p in [self.parent, *children]:
            try:
                data[p.pid] = metric(p)
            except self.ps.NoSuchProcess:
                continue
        return data

    def monitor(self):
        previous = monotonic()
        while not self.done.is_set():
            rss = sum(self.read(lambda p: p.memory_info().rss).values())
            self.peak = max(self.peak, rss // 1024)
            now = monotonic()
            self.count += 1
            self.max_gap = max(self.max_gap, now - previous)
            previous = now
            self.done.wait(0.05)

    def idle(self):
        def cpu(p):
            times = p.cpu_times()
            return times.user + times.system

        start = monotonic()
        before = self.read(cpu)
        sleep(1)
        after = self.read(cpu)
        used = sum(value - before.get(pid, 0) for pid, value in after.items())
        return round(100 * used / (monotonic() - start), 2)
