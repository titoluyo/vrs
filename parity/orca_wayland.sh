#!/bin/sh
# Solo en una cuenta de pruebas sin otro lector activo.
set -eu
if [ "$#" -ne 2 ]; then
    echo "Uso: sh parity/orca_wayland.sh target/qt/vrs-qt directorio-nuevo" >&2
    exit 2
fi
binary=$(realpath "$1")
mkdir -m 700 "$2"
HOME=$(realpath "$2")
export HOME
unset DISPLAY XAUTHORITY SWAYSOCK I3SOCK WAYLAND_DISPLAY WAYLAND_SOCKET AT_SPI_BUS_ADDRESS
export XDG_CONFIG_HOME="$HOME/config" XDG_CACHE_HOME="$HOME/cache" XDG_DATA_HOME="$HOME/data"
export XDG_RUNTIME_DIR="$HOME/runtime" GSETTINGS_BACKEND=memory
mkdir -m 700 "$XDG_RUNTIME_DIR"
export XDG_SESSION_TYPE=wayland GDK_BACKEND=wayland QT_QPA_PLATFORM=wayland
export QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 LC_ALL=C.UTF-8
# Mismos motivos que en orca.sh.
export ATSPI_DBUS_IMPLEMENTATION=dbus-daemon QT_FORCE_STDERR_LOGGING=1
printf 'one two\nhola café\ntres\n' >"$HOME/reader.txt"
printf 'xwayland disable\ndefault_border none\noutput * mode 1280x800\n' >"$HOME/sway.conf"
dbus-run-session -- sh -eu -c '
    cleanup() {
        kill ${app:-} ${reader:-} 2>/dev/null || true
        if [ -n "${reader:-}" ]; then wait "$reader" || true; fi
        kill ${hold:-} ${speaker:-} ${sway:-} 2>/dev/null || true
        wait || true
    }
    trap cleanup EXIT
    WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 WLR_RENDERER=pixman \
        sway -c "$HOME/sway.conf" >"$HOME/sway.log" 2>&1 &
    sway=$!
    for n in $(seq 100); do
        kill -0 "$sway"
        for socket in "$XDG_RUNTIME_DIR"/wayland-*; do
            if [ -S "$socket" ]; then
                export WAYLAND_DISPLAY="${socket##*/}"
                break 2
            fi
        done
        sleep 0.1
    done
    test -n "${WAYLAND_DISPLAY:-}"
    . ./parity/orca_voice.sh
    start_voice
    # Sin un teclado persistente Sway retira el foco entre dos llamadas a wtype.
    wtype -k Escape -s 90000 &
    hold=$!
    WAYLAND_DEBUG=client orca --debug-file "$HOME/orca.log" >"$HOME/reader.log" 2>&1 &
    reader=$!
    sleep 3
    kill -0 "$reader"
    wait_reader() {
        n=0
        until tail -n "+${2:-1}" "$HOME/orca.log" | grep -q "$1"; do
            kill -0 "$reader" "$app" "$hold"
            n=$((n+1))
            test "$n" -lt 100
            sleep 0.1
        done
    }
    keys() {
        wtype -s 250 "$@" -s 200
    }
    views() {
        /usr/bin/python3 parity/atspi_probe.py >"$HOME/$1.json"
        /usr/bin/python3 parity/atspi_geometry.py >"$HOME/$1-geometry.json"
    }
    if [ "${VRS_CONFIRM_PATHS:-}" = 1 ]; then
        mkdir "$HOME/one" "$HOME/two"
        for folder in one two; do
            printf "base\r\n" >"$HOME/$folder/same & name.txt"
        done
        WAYLAND_DEBUG=client "$1" "$HOME/one/same & name.txt" "$HOME/two/same & name.txt" >"$HOME/qt.log" 2>&1 &
        app=$!
        wait_reader "Locus of focus.*same & name.txt two, grupo 0"
        keys -k y -s 600 -M ctrl -k Tab -s 500 -k Return -m ctrl -s 900 -k x -s 600 -M ctrl -k q -m ctrl
        /usr/bin/python3 parity/atspi_confirm.py "$app" >"$HOME/confirm.json"
        for folder in one two; do
            printf "base\r\n" | cmp - "$HOME/$folder/same & name.txt"
        done
        kill -0 "$reader" "$app" "$hold" "$speaker"
        exit 0
    fi
    WAYLAND_DEBUG=client "$1" "$HOME/reader.txt" >"$HOME/qt.log" 2>&1 &
    app=$!
    wait_reader "Locus of focus.*reader.txt, grupo 0"
    if [ "${VRS_INDENT:-}" = 1 ]; then
        # No interrumpir el saludo del editor con la primera selección.
        wait_reader "SPEECH OUTPUT: .*reader.txt, grupo 0 text"
        sleep 2
        measure_indent() {
            sleep 1.3
            /usr/bin/python3 parity/atspi_indent.py observe "$app" >"$HOME/$1.json"
        }
        keys -M ctrl -k Home -s 350 -M shift -k Right -m shift -m ctrl
        wait_reader "Selected text of.*reader.txt, grupo 0.*one"
        measure_indent editor
        /usr/bin/python3 parity/atspi_indent.py press "$app" >/dev/null
        measure_indent actions
        keys -k Down
        measure_indent tabs
        keys -k Return
        measure_indent widths
        keys -k Up
        measure_indent three
        keys -k Return
        measure_indent applied
        /usr/bin/python3 parity/atspi_indent.py press "$app" >/dev/null
        measure_indent reopen
        keys -k Return
        measure_indent choice
        keys -k Escape
        measure_indent cancelled
        printf "one two\nhola café\ntres\n" | cmp - "$HOME/reader.txt"
        kill -0 "$reader" "$app" "$hold" "$speaker"
        exit 0
    fi
    if [ "${VRS_COMMANDS:-}" = 1 ]; then
        observe() {
            sleep 1
            /usr/bin/python3 parity/atspi_commands.py >"$HOME/$1.json"
        }
        keys -M ctrl -k Home -s 350 -M shift -k Right -m shift -m ctrl
        wait_reader "Selected text of.*reader.txt, grupo 0.*one"
        observe editor
        keys -M ctrl -M shift -k f -m shift -m ctrl -s 500 one
        observe search
        keys -M ctrl -k b -m ctrl
        observe hidden
        keys -M ctrl -k 0 -m ctrl
        observe focus
        keys -M ctrl -k b -m ctrl
        observe restored
        printf "Toggle Primary Side Bar Visibility" | wl-copy --paste-once
        keys -k F1 -s 700 -M ctrl -k v -m ctrl -s 1800
        observe palette
        keys -k Down -s 1500 -k Down -s 1300
        observe choice
        keys -k Return -s 700 -M ctrl -k 0 -m ctrl
        observe other
        keys -M ctrl -k b -m ctrl
        observe last
        printf "one two\nhola café\ntres\n" | cmp - "$HOME/reader.txt"
        kill -0 "$reader" "$app" "$hold" "$speaker"
        exit 0
    fi
    if [ "${VRS_SECONDARY:-}" = 1 ]; then
        for state in oculta visible; do
            first=$(( $(wc -l <"$HOME/orca.log") + 1 ))
            keys -M ctrl -M alt -k b -m alt -m ctrl
            wait_reader "SPEECH OUTPUT: .Barra lateral secundaria $state." "$first"
            tail -n "+$first" "$HOME/orca.log" | grep "SPEECH OUTPUT: .Barra lateral secundaria $state." >>"$HOME/secondary.log"
        done
    fi
    if [ "${VRS_PANELS:-}" = 1 ]; then
        /usr/bin/python3 parity/atspi_panels.py >"$HOME/panels.json"
    fi
    keys -M ctrl -k Home -s 300 -k backslash -m ctrl -s "${VRS_SPLIT_DELAY:-300}" -k Down
    wait_reader "reader.txt, grupo 3.*reports caret offset of 8"
    keys -M ctrl -k 1 -s 300 -k Home -s 300 -M shift -k Right -m shift -m ctrl
    wait_reader "Selected text of.*reader.txt, grupo 0.*one"
    sleep 2
    views views
    if [ -n "${VRS_CLOSE_GROUP:-}" ]; then
        if [ "$VRS_CLOSE_GROUP" = 2 ]; then
            first=$(( $(wc -l <"$HOME/orca.log") + 1 ))
            keys -M ctrl -k 2 -m ctrl
            wait_reader "Locus of focus.*reader.txt, grupo 3" "$first"
        fi
        wc -l <"$HOME/orca.log" >"$HOME/offset"
        keys -M ctrl -k w -m ctrl
        sleep 1
        /usr/bin/python3 parity/atspi_probe.py --closed "$VRS_CLOSE_GROUP" >"$HOME/last.json"
    elif [ "${VRS_TABS:-}" = 1 ]; then
        keys -M ctrl -k n -m ctrl
        wait_reader "Locus of focus.*Untitled-1, grupo 0"
        first=$(( $(wc -l <"$HOME/orca.log") + 1 ))
        /usr/bin/python3 parity/atspi_tabs.py >"$HOME/tabs.json"
        # El lector procesa la señal de foco después de la consulta AT-SPI.
        wait_reader "Selected text of.*reader.txt, grupo 0.*one" "$first"
    else
        keys -M ctrl -k b -s 300 -M shift -k x -m shift -s 300 -k 1 -m ctrl
        keys -M ctrl -k k -s 250 -k s -m ctrl
        wait_reader "Locus of focus.*Keyboard Shortcuts"
        keys -d 70 "@command:workbench.action.files.save"
        /usr/bin/python3 parity/atspi_keyboard.py >"$HOME/keyboard.json"
        sleep 1
        keys -M ctrl -k w -m ctrl
        sleep 2
        views restored
        cmp "$HOME/views.json" "$HOME/restored.json"
    fi
    printf "one two\nhola café\ntres\n" | cmp - "$HOME/reader.txt"
    kill -0 "$reader" "$app" "$hold" "$speaker"
' sh "$binary"
if [ "${VRS_CONFIRM_PATHS:-}" = 1 ]; then
    cat "$HOME/confirm.json"
    exit 0
fi
if [ "${VRS_INDENT:-}" = 1 ]; then
    /usr/bin/python3 parity/atspi_indent.py report "$HOME" "$binary" >"$HOME/report.json"
    cat "$HOME/report.json"
    exit 0
fi
if [ "${VRS_COMMANDS:-}" = 1 ]; then
    /usr/bin/python3 parity/atspi_commands.py "$HOME" "$binary" >"$HOME/report.json"
    cat "$HOME/report.json"
    exit 0
fi
mode=${VRS_SPLIT_DELAY:-300}
if [ -n "${VRS_CLOSE_GROUP:-}" ]; then
    mode=close
elif [ "${VRS_TABS:-}" = 1 ]; then
    mode=tabs
    cat "$HOME/tabs.json"
fi
/usr/bin/python3 parity/orca_wayland.py "$HOME" "$binary" "$mode" >"$HOME/report.json"
cat "$HOME/report.json"
