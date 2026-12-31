#pragma once
#include <QSplitter>

// QSplitter envía al fondo cada vista que inserta. Los lectores recorren los
// hijos en orden de apilamiento y recibirían la última columna primero.
// Los divisores quedan encima porque su zona de arrastre invade las vistas.
inline void readInOrder(QSplitter *splitter) {
    for (int i = 0; i < splitter->count(); ++i)
        splitter->widget(i)->raise();
    for (int i = 0; i < splitter->count(); ++i)
        splitter->handle(i)->raise();
}

// isVisible sigue siendo cierto cuando un contenedor recorta la vista entera.
inline bool scrolledAway(const QWidget *widget) {
    auto box = widget->rect();
    for (; !widget->isWindow() && widget->parentWidget(); widget = widget->parentWidget())
        box = box.translated(widget->pos()).intersected(widget->parentWidget()->rect());
    return box.isEmpty();
}
