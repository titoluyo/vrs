#pragma once
#include <QAccessible>
#include <QStatusBar>

// QStatusBar muestra el mensaje, pero AT-SPI no lo presenta como anuncio.
inline void showOutcome(QStatusBar *bar, const QString &message, int timeout = 0) {
    bar->showMessage(message, timeout);
    if (!bar->isVisible() || !QAccessible::isActive())
        return;
#if QT_VERSION >= QT_VERSION_CHECK(6, 8, 0)
    QAccessibleAnnouncementEvent event(bar, message);
    QAccessible::updateAccessibility(&event);
#endif
}
