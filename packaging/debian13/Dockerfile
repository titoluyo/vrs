FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
RUN apt-get update -o APT::Update::Error-Mode=any && apt-get install -y --no-install-recommends \
    libqt6core6t64 libqt6gui6 libqt6widgets6 libqt6dbus6 libqt6waylandclient6 qt6-wayland \
    libgl1 libgl1-mesa-dri libegl1 libegl-mesa0 libxkbcommon-x11-0 libxcursor1 libxi6 libxrandr2 \
    fonts-dejavu-core fonts-noto-color-emoji fonts-noto-cjk \
    python3 python3-xlib xauth xdotool xvfb weston
USER 65534:65534
WORKDIR /tmp
