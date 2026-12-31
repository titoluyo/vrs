#!/usr/bin/env bash
# Dentro de un Xvfb privado, Weston aporta el asiento de entrada a los clientes.
set -eu
XDG_RUNTIME_DIR="$(mktemp -d)"
export XDG_RUNTIME_DIR GSETTINGS_BACKEND=memory
weston --backend=x11 --renderer=pixman --shell=kiosk-shell.so --socket=lab75 \
    --no-config --width=1280 --height=800 --idle-time=0 &
pid=$!
trap 'kill "$pid" || true; wait "$pid" || true; rmdir "$XDG_RUNTIME_DIR" || true' EXIT
for i in {1..100}; do
    if test -S "$XDG_RUNTIME_DIR/lab75"; then break; fi
    sleep .05
done
test -S "$XDG_RUNTIME_DIR/lab75"
export WAYLAND_DISPLAY=lab75 XDG_SESSION_TYPE=wayland QT_QPA_PLATFORM=wayland
unset WINIT_UNIX_BACKEND
python3 lab75/run.py "$@" --wayland
