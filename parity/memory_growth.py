"""Medir el cambio de RSS al abrir otro archivo desde un editor vacío ya dimensionado."""

from hashlib import sha256
from time import sleep

from memory_trial import ORDER, SIZE, cli, profile, sample, screen
from process_metrics import document
from check_install import digest
from native_input import wait
from save_trial import editor, send

SIZES = (0, 100, 10240)


def schedule():
    # Rotar tamaños dentro de cada pareja y alternar qué editor comienza.
    for i in range(0, len(ORDER), 2):
        start = (i // 2) % len(SIZES)
        for kib in SIZES[start:] + SIZES[:start]:
            for name in ORDER[i:i + 2]:
                yield name, kib


def open_target(driver, app, system):
    for key in ("ctrl+p", "z", "Return"):
        send(driver, app, system, key)
        # Esperar la apertura del selector y el filtrado del listado asíncrono.
        sleep(1 if key != "Return" else 0.35)
    wait(lambda: driver.focused(app.pid) and "z.txt" in driver.title(app.pid),
         "No se abrió z.txt por acceso rápido", 30)


def run(work, system, egui, qt):
    import psutil

    driver, qpa = screen(system)
    binaries = dict(egui=egui, qt=qt)
    texts = {k: document(128, k) for k in SIZES}
    rows = []
    for i, (name, kib) in enumerate(schedule()):
        print(f"{i + 1} · {name} · {kib} KiB", flush=True)
        home = work / f"growth-{i}"
        env = profile(home, system, qpa)
        project = home / "project"
        project.mkdir()
        blank, target = project / "a.txt", project / "z.txt"
        blank.write_bytes(b"")
        target.write_bytes(texts[kib])
        with editor([binaries[name], project, blank], home, env, None) as app:
            process = psutil.Process(app.pid)
            driver.focus(app.pid)
            wait(lambda: driver.focused(app.pid) and blank.name in driver.title(app.pid),
                 "No se abrió el archivo inicial", 30)
            before = sample(driver, app, process, compact=True)
            try:
                open_target(driver, app, system)
            except TimeoutError:
                if system == "Darwin":
                    print(f"::error::Acceso rápido · proceso {i + 1} · {name} · {kib} KiB", flush=True)
                raise
            after = sample(driver, app, process, compact=False)
            if after["size"] != list(SIZE) or target.name not in driver.title(app.pid):
                raise RuntimeError("Cambió la geometría o el archivo durante la muestra")
            send(driver, app, system, "ctrl+shift+w")
            wait(lambda: app.poll() is not None, "No se cerró el editor", 20)
            if (app.returncode or blank.read_bytes() or target.read_bytes() != texts[kib]
                    or set(project.iterdir()) != {blank, target}):
                raise RuntimeError("Cambió el proyecto o falló el cierre")
        rows.append(dict(editor=name, kib=kib, before=before, after=after))
    return dict(qpa=qpa, rows=rows, documents={str(k): sha256(v).hexdigest() for k, v in texts.items()},
                binaries={name: digest(binary) for name, binary in binaries.items()})


if __name__ == "__main__":
    cli(run, __doc__)
