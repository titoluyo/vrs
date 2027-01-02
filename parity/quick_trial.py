"""P04 por teclado con comprobación de consulta, foco y archivos en un escritorio privado."""

from time import sleep

from fixture import digest, files
from scenarios import quick_open
from trial_session import linux_cli, session
from native_input import wait
from save_trial import editor, send, wait_title


class QuickOpen:
    def __init__(self, driver, system, app, root):
        self.driver, self.system, self.app, self.root = driver, system, app, root
        self.original = files(root)
        self.steps = []
        self.query = "c.txt"

    def key(self, *keys):
        for key in keys:
            send(self.driver, self.app, self.system, key)
            sleep(0.45 if key in ("ctrl+p", "F1", "Return", "Escape") else 0.12)

    def type_text(self, text):
        self.query = text
        for char in text:
            key = "space" if char == " " else char.lower()
            self.key("shift+" + key if char.isupper() else key)

    def check_filter(self):
        # Cada copia debe cambiar el valor anterior. La paleta puede incluir el prefijo de comando.
        full = {self.query}
        if self.query != "c.txt":
            full.add(">" + self.query)
        for selection, expected in [("shift+Left", {self.query[-1]}), ("ctrl+a", full)]:
            self.key(selection, "ctrl+c")
            if not self.driver.focused(self.app.pid) or self.driver.clipboard() not in expected:
                raise ValueError("No se confirmó el filtro")
        self.key("Right")

    def snap(self, step):
        filename = "a.txt" if step in ("A", "query-cancel", "cancel", "query-open") else "c.txt"
        wait_title(self.driver, self.app, filename, False)
        row = dict(step=step, file=filename)
        if step.startswith("query-") or step == "filtered":
            self.check_filter()
            row["filter"] = self.query
        if step in ("A", "cancel", "open", "action"):
            self.key("z")
            wait_title(self.driver, self.app, filename, True)
            self.key("ctrl+z")
            wait_title(self.driver, self.app, filename, False)
            row["edit_undo"] = True
        if files(self.root) != self.original:
            raise ValueError("Se modificó el proyecto")
        self.steps.append(row)


def exercise(root, command, system, driver, env, desktop, code, egui):
    with editor([*command, root, root / "a.txt"], root.parent / "home", env, desktop) as app:
        ui = QuickOpen(driver, system, app, root)
        driver.focus(app.pid)
        wait_title(driver, app, "a.txt", False)
        sleep(5 if code else 1)
        ui.key("ctrl+Home")
        ui.snap("A")
        quick_open(ui, "vrs" if egui else "code" if code else "qt")
        ui.key("ctrl+q" if code else "ctrl+shift+w")
        wait(lambda: app.poll() is not None, "El editor no se cerró")
        if app.returncode or files(root) != ui.original:
            raise ValueError("Cierre anómalo o contenido alterado")
    return dict(binary=digest(command[0]), qpa=env["QT_QPA_PLATFORM"], steps=ui.steps)


def run(base, binary, system, desktop=None, *, egui=False, **options):
    return session(exercise, base, binary, system, desktop, egui=egui, **options)


if __name__ == "__main__":
    linux_cli(run, __doc__, option="egui")
