#!/usr/bin/env bash
# Desde la raíz de VRS, con paquetes internos de confianza.
set -euo pipefail
packages=${1:?Se requiere el directorio de candidatos}
extra=()
options=()
shift
if [[ ${1:-} == --clipboard ]]; then
    options+=(--clipboard)
    shift
fi
if (( $# )); then
    if [[ $# != 2 || $1 != --fallback ]]; then
        echo "Uso: $0 candidatos [--clipboard] [--fallback anteriores]" >&2
        exit 2
    fi
    # Solo los nombres del segundo directorio llevan el prefijo ./ en GNU tar.
    previous=$(realpath -- "$2")
    extra=(--transform='s|^\./|previous/|' -C "$previous" ./packages.json ./vrs-qt.tar.gz ./vrs-desktop.tar.gz)
    options+=(--fallback)
fi
image=$(docker build --quiet - < packaging/debian13/Dockerfile)
tar -cf - scripts/{cargo_notices,debian_runtime,check_install,smoke_install,check_recovery,linux_candidate,native_cases,native_conflict,native_ime,native_prompts,native_recovery,compare_arch,qt_runtime}.py \
    -C "$packages" packages.json vrs-qt.tar.gz vrs-desktop.tar.gz "${extra[@]}" |
    docker run -i --rm --init --network none --read-only --cap-drop ALL \
        --security-opt no-new-privileges --tmpfs /tmp:rw,exec,nosuid,nodev,mode=1777,size=512m \
        "$image" sh -ec '
            cd "$(mktemp -d)"
            tar -xf -
            export HOME="$PWD" PYTHONDONTWRITEBYTECODE=1
            exec python3 scripts/debian_runtime.py "$@"
        ' sh "${options[@]}"
