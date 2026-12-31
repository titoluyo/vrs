"""P02 ampliado en Xvfb privado con el perfil de referencia de Linux."""

from probe import run

STEPS = {
    "A": ("mousemove", 94, 129, "click", 1, "mousemove", 1250, 775),
    "down": ("key", "Down"),
    "accept": ("key", "Return"),
    "open": ("mousemove", 91, 107, "click", 1, "mousemove", 1250, 775),
    "right": ("key", "Right"),
    "parent": ("key", "Left"),
    "fold": ("key", "Left"),
    "expand": ("key", "Right"),
    "child": ("key", "Right"),
    "enter": ("key", "Return"),
}


def observe(image, title):
    selected = []
    focused = []
    for row, y in enumerate((96, 118, 140, 162)):
        fill = image.getpixel((212, y + 11))[:3]
        if fill in ((4, 57, 94), (55, 55, 61)):
            selected.append(row)
        if image.getpixel((212, y))[:3] == (0, 120, 212):
            focused.append(row)
    return dict(document=title.split(" — ")[0].split(" - ")[0],
                selected=selected, focused=focused)


if __name__ == "__main__":
    run(__doc__, STEPS, observe, "explorer/keys")
