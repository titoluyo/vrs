"""Orden de liberación de P06 con los clientes Wayland de Sway."""

from functools import partial

from release_order import run
from sway_session import CONFIG
from x11 import run as command, run_cases


if __name__ == "__main__":
    run_cases(__file__, partial(run, wayland=True), compositor=command("sway", "-v"), config=CONFIG)
