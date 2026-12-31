# Cargar solo desde orca.sh en la sesión D-Bus privada.
start_voice() {
    export SPEECHD_ADDRESS="unix_socket:$XDG_RUNTIME_DIR/voice.sock"
    export ALSA_CONFIG_PATH="$HOME/alsa.conf" VRS_PCM="$HOME/voice.raw"
    export PULSE_SERVER="unix:$XDG_RUNTIME_DIR/disabled"
    mkdir -p "$HOME/voice/modules" "$HOME/log"
    cat >"$ALSA_CONFIG_PATH" <<'ALSA'
pcm.silent { type null }
pcm.voice {
    type file
    slave.pcm silent
    file { @func getenv vars [ VRS_PCM ] default "/dev/null" }
    format "raw"
    truncate 0
}
ALSA
    cat >"$HOME/voice/speechd.conf" <<'CONF'
AudioOutputMethod "alsa"
AudioALSADevice "voice"
AddModule "espeak-ng" "sd_espeak-ng" "espeak-ng.conf"
DefaultModule espeak-ng
CONF
    touch "$HOME/voice/modules/espeak-ng.conf"
    speech-dispatcher -s -c unix_socket -S "$XDG_RUNTIME_DIR/voice.sock" \
        -P "$XDG_RUNTIME_DIR/voice.pid" -t 0 -C "$HOME/voice" -l 5 -L "$HOME/log" \
        ${VRS_SPEECH_MODULES:+-m "$VRS_SPEECH_MODULES"} >"$HOME/server.log" 2>&1 &
    speaker=$!
    n=0
    until [ -S "$XDG_RUNTIME_DIR/voice.sock" ]; do
        kill -0 "$speaker"
        n=$((n+1))
        test "$n" -lt 100
        sleep 0.05
    done
}
