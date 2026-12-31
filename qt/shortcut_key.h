#pragma once
#include <QKeyEvent>
#include <QOperatingSystemVersion>

// Con Cmd+Mayús, Cocoa puede entregar la llave en lugar del corchete.
// Mantener el texto original para la entrada normal y la composición.
inline int shortcutKey(const QKeyEvent &event,
                       QOperatingSystemVersion::OSType platform = QOperatingSystemVersion::currentType()) {
    if (platform == QOperatingSystemVersion::MacOS &&
        event.modifiers() == (Qt::ControlModifier | Qt::ShiftModifier)) {
        if (event.key() == Qt::Key_BraceLeft)
            return Qt::Key_BracketLeft;
        if (event.key() == Qt::Key_BraceRight)
            return Qt::Key_BracketRight;
    }
    return event.key();
}
