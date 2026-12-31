"""Linux. Ejecutar desde la raíz después de compilar measure en release."""
import subprocess
import tempfile
from pathlib import Path

def run(*args):
    return subprocess.check_output(["target/release/examples/measure", *args], text=True).strip()

with tempfile.TemporaryDirectory() as folder, open("benchmarks/index.csv", "w") as out:
    print("mode,run,KiB,width,open_us,first_us,p50_us,p95_us,peak_KiB,advance_us", file=out)
    path = Path(folder) / "document"
    for mode in ("ascii", "progressive", "advance"):
        ascii_only = mode == "ascii"
        pattern = b"x" if ascii_only else "cafe\u0301 東京 👩🏽‍💻 🇪🇸 مرحبا ".encode()
        newline = b"\n" if ascii_only else b"\r\n"
        for size in (100, 1024, 10240):
            for width in (80 if ascii_only else 128, 65536):
                n, pad = divmod(width - len(newline), len(pattern))
                line = pattern * n + b"x" * pad + newline
                lines, tail = divmod(size * 1024, width)
                path.write_bytes(line * lines + b"x" * tail)
                for trial in range(1, 4):
                    print(mode, trial, size, width, run(path, mode), sep=",", file=out)

with open("benchmarks/history.csv", "w") as out:
    print("mode,run,edit_us,peak_KiB,retained", file=out)
    for trial in range(1, 4):
        for mode in ("limited", "unlimited"):
            print(mode, trial, run("--history", mode), sep=",", file=out)
