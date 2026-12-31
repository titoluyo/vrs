"""P03 ampliado en Xvfb privado con el perfil de referencia de Linux."""

from time import sleep

from probe import run
from x11 import xd

STEPS = {
    "start": (),
    "held": ("keydown", "ctrl", "key", "Tab"),
    "down": ("key", "Down"),
    "wrap": ("key", "Down"),
    "back": ("key", "Up"),
    "up": ("key", "Up"),
    "up2": ("key", "Up"),
    "cancel": ("key", "Escape", "keyup", "ctrl"),
    "held2": ("keydown", "ctrl", "key", "Tab"),
    "close": ("mousemove", 921, 44, "click", 1),
    "released": ("keyup", "ctrl"),
    "check": ("keydown", "ctrl", "key", "Tab"),
    "end": ("key", "Escape", "keyup", "ctrl"),
    "again": ("keydown", "ctrl", "key", "Tab"),
    "accept": ("key", "Return"),
    "final": ("keyup", "ctrl"),
}


def prepare():
    for x, y in [(94, 129), (94, 151), (92, 107), (120, 129), (94, 151), (94, 173)]:
        count = 1 if (x, y) == (92, 107) else 2
        xd("mousemove", x, y, "click", "--repeat", count, "--delay", 85, 1)
        sleep(0.65)
    xd("mousemove", 1250, 775)


def observe(image, title):
    pixels = [image.getpixel((630, y))[:3] for y in (22, 44, 66)]
    selected = [i for i, rgb in enumerate(pixels) if rgb == (4, 57, 94)]
    opened = bool(selected) or pixels[0] == (34, 34, 34)
    return [title.split()[0], opened, selected]


if __name__ == "__main__":
    run(__doc__, STEPS, observe, "recent", prepare)
