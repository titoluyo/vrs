#!/bin/sh
# Usar únicamente con una cuenta de pruebas, Orca y el SDK de Qt instalados.
set -eu
output=$1
mkdir "$output"
export HOME="$(realpath "$output")"
export XDG_CONFIG_HOME="$HOME/config" XDG_CACHE_HOME="$HOME/cache"
export XDG_RUNTIME_DIR="$HOME/runtime" GSETTINGS_BACKEND=memory
mkdir -m 700 "$XDG_RUNTIME_DIR"
export QT_QPA_PLATFORM=xcb QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1
c++ -std=c++17 -fPIC "$(dirname "$0")/control.cpp" -o "$HOME/control" $(pkg-config --cflags --libs Qt6Widgets)
xvfb-run -a dbus-run-session -- sh -eu -c '
    orca -d speech -d braille --debug-file "$HOME/orca.log" >"$HOME/reader.log" 2>&1 &
    reader=$!
    trap "kill $reader 2>/dev/null || true; wait || true" EXIT
    sleep 3
    kill -0 "$reader"
    "$HOME/control" >"$HOME/qt.log" 2>&1
    cat "$HOME/qt.log"
'
