"""Medir el RSS al abrir otra pestaña en clientes Wayland de Sway anidado."""

from memory_growth import measure
from memory_trial import SIZE, cli, screen
from native_input import wait
from save_linux import Wayland, linux_session


class Tiled(Wayland):
    def size(self, pid):
        node = self.screen.current()
        if not node or node["pid"] != pid or not node["focused"]:
            raise RuntimeError("Cambió el cliente Wayland durante la medición")
        rect = node["rect"]
        return rect["width"], rect["height"]

    def resize(self, pid):
        wait(lambda: self.size(pid) == (1280, 800), "Tamaño inicial inesperado", 8)
        self.screen.resize(*SIZE)


def run(work, system, egui, qt):
    if system != "Linux":
        raise ValueError("Se requiere Linux")
    screen(system)  # Exigir el Xvfb privado antes de iniciar Sway.
    base = work / "sway"
    (base / "home").mkdir(parents=True)
    with linux_session(base, True) as (host, env):
        driver = Tiled(host.screen)

        def prepare(home):
            home.mkdir()
            wait(lambda: not driver.screen.clients(), "Quedan clientes de la medición anterior", 8)
            driver.screen.resize(1280, 800)
            return dict(env, HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"),
                        XDG_CACHE_HOME=str(home / ".cache"), TMPDIR=str(home))

        data = measure(work, system, egui, qt, driver, "wayland", prepare)
        data.update(compositor="sway", xwayland=False, initial_size=[1280, 800])
        return data


if __name__ == "__main__":
    cli(run, __doc__)
