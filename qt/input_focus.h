#pragma once
#include <QEvent>
#include <QKeyEvent>
#include <QWidget>

// Cocoa se reserva Ctrl+Tab. Qt lo ofrece como atajo y no envía después KeyPress.
inline bool tabShortcut(const QKeyEvent &event) {
#ifdef Q_OS_MACOS
    return event.modifiers().testFlag(Qt::MetaModifier)
        && (event.key() == Qt::Key_Tab || event.key() == Qt::Key_Backtab);
#else
    Q_UNUSED(event);
    return false;
#endif
}

// Un control puede seguir recibiendo eventos encolados tras perder el foco.
// Consumir las teclas evita que Qt las propague a la ventana. El IME debe
// saber que el destinatario anterior no aceptó la composición.
inline bool discardLateInput(const QWidget &target, QEvent *event) {
    const auto type = event->type();
    if (type != QEvent::KeyPress && type != QEvent::KeyRelease
        && type != QEvent::ShortcutOverride && type != QEvent::InputMethod)
        return false;
    // La ventana puede tener un editor enfocado antes de mostrarse.
    // Comprobar la visibilidad de la rama del control dentro de ella.
    const auto *window = target.window();
    if (window->focusWidget() == &target && target.isVisibleTo(window))
        return false;
    event->setAccepted(type != QEvent::InputMethod);
    return true;
}
