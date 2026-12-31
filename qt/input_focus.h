#pragma once
#include <QEvent>
#include <QWidget>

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
