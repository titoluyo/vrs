"""Diferencias entre versiones en el registro de depuración de Orca."""

import re


def plain(log):
    # Orca 51 añade la dirección del objeto después de su nombre. Cambia en
    # cada consulta y no identifica el control. Los objetos sin nombre ya la
    # mostraban en Orca 48 y conservan el texto original.
    return re.sub(r"(?<=') \(0x[0-9a-f]+\)(?=\])", "", log)
