#!/bin/sh
# Ejecutar solo en una cuenta de prueba. Los eventos se envían en un Xvfb privado.
set -eu
if [ "$#" -ne 2 ]; then
    echo "Uso: sh parity/orca.sh target/qt/vrs-qt directorio-nuevo" >&2
    exit 2
fi
binary=$(realpath "$1")
mkdir -m 700 "$2"
HOME="$(realpath "$2")"
export HOME
export XDG_CONFIG_HOME="$HOME/config" XDG_CACHE_HOME="$HOME/cache"
export XDG_RUNTIME_DIR="$HOME/runtime" GSETTINGS_BACKEND=memory
mkdir -m 700 "$XDG_RUNTIME_DIR"
# El escritorio puede fijar Wayland para las aplicaciones que se inician aquí.
unset WAYLAND_DISPLAY WAYLAND_SOCKET SWAYSOCK I3SOCK AT_SPI_BUS_ADDRESS GDK_BACKEND
export XDG_SESSION_TYPE=x11 QT_QPA_PLATFORM=xcb QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1
# dbus-broker necesita systemd, ausente en este bus. Con journald, Qt omite
# stderr al redirigirlo y los avisos que se cuentan abajo no llegarían a qt.log.
export ATSPI_DBUS_IMPLEMENTATION=dbus-daemon QT_FORCE_STDERR_LOGGING=1
export VRS_SAMPLE="$HOME/reader.txt" VRS_QUICK=0
case "${VRS_FILES:-}" in
    1|button|history) VRS_QUICK=1 ;;
    conflict|group|overflow|overflow-paced|burst|cycle|close|recent|start-file|start-folder|unicode)
        VRS_QUICK=1
        export QT_LOGGING_RULES="qt.accessibility.cache.debug=true"
        ;;
esac
if [ "${VRS_FILES:-}" = unicode ]; then
    /usr/bin/python3 parity/atspi_unicode.py --fixture
    VRS_SAMPLE="$HOME/edición 東京.txt"
elif [ "$VRS_QUICK" = 1 ]; then
    export VRS_SAMPLE="$HOME/project" VRS_QUICK=1
    mkdir -p "$VRS_SAMPLE/a" "$VRS_SAMPLE/b"
    printf uno >"$VRS_SAMPLE/a/nota.txt"
    printf dos >"$VRS_SAMPLE/b/nota.txt"
    if [ "$VRS_FILES" = burst ]; then /usr/bin/python3 parity/atspi_burst.py --fixture; fi
    if [ "$VRS_FILES" = start-file ]; then VRS_SAMPLE="$VRS_SAMPLE/a/nota.txt"; fi
elif [ "${VRS_SCROLL:-}" = 1 ]; then
    /usr/bin/python3 parity/atspi_scroll.py --fixture >"$HOME/reader.txt"
else
    printf 'one two\nhola café\ntres\n' >"$HOME/reader.txt"
fi
xvfb-run -a -s '-screen 0 1440x960x24 -dpi 96' dbus-run-session -- sh -eu -c '
    weston=
    app=
    speaker=
    reader=
    cleanup() {
        # Orca usa el sintetizador para despedirse durante el cierre.
        if [ -n "$reader" ]; then
            kill "$reader" 2>/dev/null || true
            # Al volver de los atajos pueden quedar consultas de AT-SPI
            # pendientes. Cerrar también el editor antes de esperar al lector.
            case "$VRS_QUICK:${VRS_FILES:-}" in
                0:*|1:group|1:overflow|1:overflow-paced)
                    if [ -n "$app" ]; then
                        kill "$app" 2>/dev/null || true
                        app=
                    fi
                    ;;
            esac
            wait "$reader" || true
        fi
        kill ${app:-} ${weston:-} ${speaker:-} 2>/dev/null || true
        wait || true
    }
    trap cleanup EXIT
    speech=-d
    if [ "$VRS_QUICK" = 1 ]; then
        if [ "${VRS_VOICE:-}" = 1 ]; then
            . ./parity/orca_voice.sh
            start_voice
        else
            # Registrar el texto sin conectar al sintetizador del usuario.
            export SPEECHD_ADDRESS="unix:$XDG_RUNTIME_DIR/disabled.sock"
        fi
        speech=-e
    fi
    # Orca 51 retiró -e y -d. La voz queda activa y se desconecta del usuario
    # mediante SPEECHD_ADDRESS.
    if orca --help | grep -q -- "--disable"; then
        set -- "$1" "$speech" speech -d braille
    else
        if [ -z "${SPEECHD_ADDRESS:-}" ]; then
            export SPEECHD_ADDRESS="unix:$XDG_RUNTIME_DIR/disabled.sock"
        fi
        set -- "$1"
    fi
    binary=$1
    shift
    orca "$@" --debug-file "$HOME/orca.log" >"$HOME/reader.log" 2>&1 &
    reader=$!
    sleep 3
    kill -0 "$reader"
    if [ "${VRS_FILES:-}" = unicode ]; then
        set -- "$binary" "$HOME/otro.txt" "$VRS_SAMPLE"
    else
        set -- "$binary" "$VRS_SAMPLE"
    fi
    if [ -n "${VRS_WESTON:-}" ]; then
        "$VRS_WESTON" --backend=x11 --renderer=pixman --shell=kiosk-shell.so \
            --socket=vrs-orca --no-config --width=1280 --height=800 --idle-time=0 \
            >"$HOME/weston.log" 2>&1 &
        weston=$!
        n=0
        until [ -S "$XDG_RUNTIME_DIR/vrs-orca" ]; do
            kill -0 "$weston"
            n=$((n+1))
            test "$n" -lt 100
            sleep 0.05
        done
        env -u DISPLAY -u XAUTHORITY XDG_SESSION_TYPE=wayland QT_QPA_PLATFORM=wayland \
            WAYLAND_DISPLAY=vrs-orca WAYLAND_DEBUG=client \
            "$@" >"$HOME/qt.log" 2>&1 &
        app=$!
        sleep 1
        n=0
        until grep -q "xdg_toplevel.*set_title" "$HOME/qt.log"; do
            kill -0 "$app"
            n=$((n+1))
            test "$n" -lt 100
            sleep 0.1
        done
        xdotool mousemove 640 400 click 1
    else
        "$@" >"$HOME/qt.log" 2>&1 &
        app=$!
        sleep 1
        n=0
        while true; do
            window=$(xdotool search --onlyvisible --class "^vrs-qt$" | tail -1)
            if [ -n "$window" ]; then break; fi
            kill -0 "$app"
            n=$((n+1))
            test "$n" -lt 100
            sleep 0.1
        done
        xdotool windowfocus "$window"
    fi
    prepare_views() {
        xdotool key --delay 300 ctrl+Home ctrl+backslash Down
        # Esperar a que Orca lea el segundo cursor antes de cambiar el foco.
        n=0
        until grep -q "reader.txt, grupo 3.*reports caret offset of 8" "$HOME/orca.log"; do
            kill -0 "$reader"
            n=$((n+1))
            test "$n" -lt 30 || break
            sleep 0.1
        done
        xdotool key --delay 300 ctrl+1 ctrl+Home
        # Weston inicia la repetición a los 400 ms. Soltar las tres teclas antes.
        xdotool key --delay 90 ctrl+shift+Right
        sleep 1
    }
    if [ "$VRS_QUICK" = 1 ]; then
        case "$VRS_FILES" in
            history) probe=atspi_history ;;
            close) probe=atspi_close ;;
            conflict) probe=atspi_conflict ;;
            group) probe=atspi_group ;;
            overflow|overflow-paced) probe=atspi_overflow ;;
            burst) probe=atspi_burst ;;
            cycle) probe=atspi_cycle ;;
            unicode) probe=atspi_unicode ;;
            recent) probe=atspi_recent ;;
            start-file|start-folder) probe=atspi_start ;;
            *) probe=atspi_files ;;
        esac
        /usr/bin/python3 "parity/$probe.py" >"$HOME/files.json"
        cat "$HOME/files.json" >"$HOME/observed.txt"
    elif [ "${VRS_RECORD:-}" = 1 ] || [ "${VRS_ORDER:-}" = 1 ]; then
        prepare_views
        /usr/bin/python3 parity/atspi_probe.py >"$HOME/views.json"
        xdotool key --delay 180 ctrl+k ctrl+s
        sleep 1
        if [ "${VRS_ORDER:-}" = 1 ]; then
            probe=atspi_order
        else
            probe=atspi_record
        fi
        /usr/bin/python3 "parity/$probe.py" >"$HOME/observed.txt"
        xdotool key ctrl+w
        sleep 1
        /usr/bin/python3 parity/atspi_probe.py >"$HOME/restored.json"
        cmp "$HOME/views.json" "$HOME/restored.json"
        printf "one two\nhola café\ntres\n" | cmp - "$VRS_SAMPLE"
    elif [ "${VRS_PALETTE:-}" = 1 ]; then
        xdotool key F1
        sleep 0.5
        xdotool type --delay 20 "workbench.action.files.save"
        sleep 0.5
        /usr/bin/python3 parity/atspi_palette.py >"$HOME/observed.txt"
        xdotool key ctrl+f
        sleep 0.5
        /usr/bin/python3 parity/atspi_keyboard.py >"$HOME/keyboard.json"
        xdotool key ctrl+w
        sleep 0.5
        printf "one two\nhola café\ntres\n" | cmp - "$VRS_SAMPLE"
    elif [ "${VRS_SCROLL:-}" = 1 ]; then
        xdotool key --delay 90 ctrl+Home ctrl+shift+Right
        sleep 1
        /usr/bin/python3 parity/atspi_scroll.py >"$HOME/scroll.json"
        grep -F "Selected text of" "$HOME/orca.log" | grep -F "reader.txt, grupo 0" | grep -F "one" | tail -1 >"$HOME/observed.txt"
        test -s "$HOME/observed.txt"
        cat "$HOME/scroll.json"
    elif [ -n "${VRS_EDITS:-}" ]; then
        prepare_views
        detail=
        count=16
        if [ "$VRS_EDITS" = control ]; then
            detail=--control
            count=0
        fi
        /usr/bin/python3 parity/atspi_edits.py $detail >"$HOME/events.json"
        grep -F "Dequeued object:text-changed:" "$HOME/orca.log" | grep -F "reader.txt, grupo " | cut -d " " -f 3- >"$HOME/observed.txt"
        test "$(wc -l <"$HOME/observed.txt")" -eq "$count"
    else
        prepare_views
        /usr/bin/python3 parity/atspi_probe.py >"$HOME/views.json"
        /usr/bin/python3 parity/atspi_geometry.py >"$HOME/views-geometry.json"
        xdotool key --delay 220 ctrl+b ctrl+shift+x ctrl+1
        sleep 1
        xdotool key --delay 180 ctrl+k ctrl+s
        sleep 1
        xdotool type --delay 20 "@command:workbench.action.files.save"
        sleep 1
        /usr/bin/python3 parity/atspi_keyboard.py >"$HOME/keyboard.json"
        xdotool key ctrl+w
        sleep 1
        /usr/bin/python3 parity/atspi_probe.py >"$HOME/restored.json"
        /usr/bin/python3 parity/atspi_geometry.py >"$HOME/restored-geometry.json"
        grep -m 1 "reader.txt, grupo 3.*reports caret offset of 8" "$HOME/orca.log" >"$HOME/observed.txt"
        grep -m 1 "FOCUS MANAGER: Locus of focus.*Keyboard Shortcuts" "$HOME/orca.log" >>"$HOME/observed.txt"
        grep -F "Selected text of" "$HOME/orca.log" | grep -F "reader.txt, grupo 0" | grep -F "one" | tail -1 >>"$HOME/observed.txt"
        grep -F "FOCUS MANAGER: Locus of focus" "$HOME/orca.log" | grep -F "reader.txt, grupo 0" | tail -1 >>"$HOME/observed.txt"
        test "$(wc -l <"$HOME/observed.txt")" -eq 4
        cat "$HOME/views.json" "$HOME/keyboard.json" "$HOME/restored.json"
    fi
    if grep -F "Received text event for invalid interface" "$HOME/qt.log" >&2; then
        exit 1
    fi
    if [ -n "$weston" ]; then
        grep -m 1 "xdg_toplevel.*set_title" "$HOME/qt.log" >"$HOME/protocol.txt"
        grep -m 1 "wl_keyboard.*enter(" "$HOME/qt.log" >>"$HOME/protocol.txt"
        grep -m 1 "wl_keyboard.*key(" "$HOME/qt.log" >>"$HOME/protocol.txt"
    fi
    cat "$HOME/observed.txt"
' sh "$binary"
if [ "${VRS_FILES:-}" = start-file ]; then
    /usr/bin/python3 parity/atspi_start.py --reader >"$HOME/focus.json"
    cat "$HOME/focus.json"
fi
if [ "$VRS_QUICK" = 1 ] && [ "${VRS_VOICE:-}" = 1 ]; then
    /usr/bin/python3 parity/orca_voice.py "$HOME" >"$HOME/voice.json"
    cat "$HOME/voice.json"
fi
if [ "${VRS_FILES:-}" = conflict ]; then
    /usr/bin/python3 parity/atspi_conflict.py --reader >"$HOME/conflict.json"
    cat "$HOME/conflict.json"
fi
