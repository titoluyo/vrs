#pragma once
#include <QLabel>
#include <QToolButton>
#include <QBoxLayout>
#include "vrs-qt-bridge/src/lib.rs.h"

inline QString labelOf(const rust::String &text) {
    return QString::fromUtf8(text.data(), qsizetype(text.size()));
}

template<class Layout>
Layout *arrange(QWidget *parent, int margin = 0) {
    auto *layout = new Layout(parent);
    layout->setContentsMargins(margin, margin, margin, margin);
    layout->setSpacing(0);
    return layout;
}

// Un rótulo puede recortarse. Con una fuente ancha, su texto no debe fijar
// el mínimo de la ventana, ni siquiera desde una vista lateral oculta.
inline void decorative(QLabel *label) {
    label->setMinimumWidth(1);
}

// Aplicar la negrita sin crear un documento HTML ni emitir cambios de
// texto editable al mostrar una etiqueta estática con AT-SPI activo.
inline QLabel *headingLabel(QWidget *parent, const QString &title) {
    auto *label = new QLabel(parent);
    label->setTextFormat(Qt::PlainText);
    label->setText(title);
    label->setStyleSheet("font-weight:bold;");
    decorative(label);
    return label;
}

inline QToolButton *tool(QWidget *parent, const QString &text, const QString &name, int width = 24) {
    auto *button = new QToolButton(parent);
    button->setText(text);
    button->setToolTip(name);
    button->setAccessibleName(name);
    button->setFixedSize(width, 24);
    button->setFocusPolicy(Qt::NoFocus);
    return button;
}
