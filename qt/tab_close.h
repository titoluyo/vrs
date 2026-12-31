#pragma once
#include "tabs.h"
#include <QToolButton>
#include <QPainter>

class TabClose final : public QToolButton {
public:
    explicit TabClose(QWidget *parent) : QToolButton(parent) {
        setFocusPolicy(Qt::NoFocus);
        setFixedSize(20, 20);
        setToolTip(tr("Cerrar pestaña"));
    }

    explicit TabClose(Tabs *parent) : TabClose(static_cast<QWidget *>(parent)) {
        tabs = parent;
    }

    QRect visibleBox() const {
        return tabs ? tabs->tabArea().translated(-pos()).intersected(rect()) : rect();
    }

    void sync(const QString &name, bool modified, bool current) {
        setAccessibleName(tr("Cerrar %1").arg(name));
        setAccessibleDescription(modified ? tr("Cambios sin guardar") : QString());
        if (modified != dirty || current != selected) {
            dirty = modified;
            selected = current;
            update();
        }
    }

private:
    // El selector de recientes también usa este botón, fuera de la barra.
    const Tabs *tabs = nullptr;
    bool dirty = false;
    bool selected = false;

    bool hitButton(const QPoint &point) const override {
        return visibleBox().contains(point);
    }

    void paintEvent(QPaintEvent *) override {
        const bool overButton = underMouse();
        if (!dirty && !selected && !overButton && !(tabs && tabs->pointsAt(this)))
            return;
        QPainter painter(this);
        painter.setClipRect(visibleBox());
        painter.setRenderHint(QPainter::Antialiasing);
        const bool dot = dirty && !overButton;
        const QColor ink(!selected && dot ? "#aaaaaa" : "#cccccc");
        if (dot) {
            painter.setBrush(ink);
            painter.setPen(Qt::NoPen);
            painter.drawEllipse(QPoint(10, 10), 4, 4);
        } else {
            if (overButton) {
                painter.setPen(Qt::NoPen);
                painter.setBrush(QColor(tabs && !selected ? "#404040" : "#393939"));
                painter.drawRoundedRect(rect(), 4, 4);
            }
            painter.setPen(ink);
            painter.drawLine(6, 6, 14, 14);
            painter.drawLine(6, 14, 14, 6);
        }
    }
};
