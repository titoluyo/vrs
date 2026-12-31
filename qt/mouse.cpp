#include "editor.h"
#include "window.h"
#include <QGuiApplication>
#include <QMouseEvent>
#include <QScrollBar>
#include <QStyleHints>
#include <QTimer>
#include <algorithm>
#include <cstdlib>

void Editor::startSpan(QMouseEvent *event, vrs::Point origin, vrs::Point point, vrs::PointerSpan span) {
    if (!owner.selectSpan(id, origin, point, span))
        return;
    mouseSelection = MouseSelection{origin, event->pos(), event->timestamp(), span};
    dragPoint = event->pos();
    if (span == vrs::PointerSpan::Lines)
        lineAnchor = origin;
}

void Editor::mousePressEvent(QMouseEvent *event) {
    if (retired)
        return;
    const auto previous = mouseSelection;
    cancelMouseSelection();
    if (event->button() == Qt::LeftButton) {
        const auto point = hit(event->pos());
        const auto modifiers = event->modifiers();
        if (!composing() && (!modifiers || modifiers == Qt::ShiftModifier) && onLineNumber(event->pos())) {
            if (!modifiers)
                startSpan(event, point, point, vrs::PointerSpan::Lines);
            else if (lineAnchor)
                startSpan(event, *lineAnchor, point, vrs::PointerSpan::Lines);
            else
                startSpan(event, anchor, point, vrs::PointerSpan::ToLine);
            return;
        }
        lineAnchor.reset();
        // Qt entrega el tercer clic como una pulsación normal.
        const auto *hints = QGuiApplication::styleHints();
        if (previous && previous->span == vrs::PointerSpan::Words && !modifiers &&
            event->timestamp() - previous->timestamp <= quint64(hints->mouseDoubleClickInterval()) &&
            (event->pos() - previous->pixel).manhattanLength() <= hints->mouseDoubleClickDistance()) {
            startSpan(event, point, point, vrs::PointerSpan::Lines);
        } else if (owner.selectAt(id, point, event->modifiers().testFlag(Qt::ShiftModifier))) {
            dragPoint = event->pos();
        }
    } else if (event->button() == Qt::MiddleButton && primaryTimer && !composing()) {
        owner.pastePrimary(*this, hit(event->pos()));
    }
}

void Editor::mouseDoubleClickEvent(QMouseEvent *event) {
    if (retired)
        return;
    if (event->button() != Qt::LeftButton || event->modifiers() || composing() || onLineNumber(event->pos()))
        return mousePressEvent(event);
    cancelMouseSelection();
    const auto point = hit(event->pos());
    startSpan(event, point, point, vrs::PointerSpan::Words);
}

void Editor::stopDrag() {
    dragTimer->stop();
    dragPoint.reset();
}

void Editor::cancelMouseSelection() {
    stopDrag();
    mouseSelection.reset();
}

bool Editor::viewportEvent(QEvent *event) {
    if (event->type() == QEvent::UngrabMouse && dragPoint)
        cancelMouseSelection();
    return QAbstractScrollArea::viewportEvent(event);
}

void Editor::mouseReleaseEvent(QMouseEvent *event) {
    // Conservar el doble clic hasta que pueda llegar el tercero.
    if (event->button() == Qt::LeftButton)
        stopDrag();
}

void Editor::mouseMoveEvent(QMouseEvent *event) {
    if (!dragPoint)
        return;
    if (!event->buttons().testFlag(Qt::LeftButton)) {
        cancelMouseSelection();
        return;
    }
    dragPoint = event->pos();
    extendDrag();
}

void Editor::extendDrag() {
    // Limitar la consulta a la zona visible aunque el puntero esté muy lejos.
    const auto bounds = viewport()->rect();
    if (!dragPoint || !active || retired || composing() || bounds.isEmpty()) {
        cancelMouseSelection();
        return;
    }
    const QPoint pixel(std::clamp(dragPoint->x(), std::min(gutter(), bounds.right()), bounds.right()),
                       std::clamp(dragPoint->y(), 0, bounds.bottom()));
    const auto point = hit(pixel);
    const bool accepted = mouseSelection
        ? owner.selectSpan(id, mouseSelection->origin, point, mouseSelection->span)
        : owner.selectAt(id, point, true);
    if (!accepted) {
        cancelMouseSelection();
        return;
    }
    if (mouseSelection && mouseSelection->span == vrs::PointerSpan::Lines)
        lineAnchor = mouseSelection->origin;
    if (!dragPoint || bounds.contains(*dragPoint))
        dragTimer->stop();
    else if (!dragTimer->isActive())
        dragTimer->start();
}

void Editor::scrollDrag() {
    // El ritmo depende de la distancia al borde, no de la frecuencia del ratón.
    if (!dragPoint || !isVisible() || !isEnabled()) {
        cancelMouseSelection();
        return;
    }
    const auto advance = [](QScrollBar *bar, int position, int extent, int unit) {
        const qint64 outside = qint64(position) - std::clamp(position, 0, std::max(0, extent - 1));
        if (!outside)
            return false;
        auto steps = std::min<qint64>(8, 1 + std::abs(outside) / 16);
        // Acelerar sobre líneas largas con un máximo de una página por turno.
        if (bar->orientation() == Qt::Horizontal)
            steps = std::min(steps * steps, qint64(std::max(1, bar->pageStep() / unit)));
        const auto delta = (outside < 0 ? -steps : steps) * unit;
        const int before = bar->value();
        bar->setValue(int(std::clamp<qint64>(before + delta, 0, bar->maximum())));
        return before != bar->value();
    };
    const auto position = *dragPoint;
    const bool vertical = advance(verticalScrollBar(), position.y(), viewport()->height(),
                                  grid.singleStep());
    const bool horizontal = (!mouseSelection || mouseSelection->span == vrs::PointerSpan::Words) &&
        advance(horizontalScrollBar(), position.x(), viewport()->width(),
                std::max(1, fontMetrics().horizontalAdvance(' ')) * 4);
    if (vertical || horizontal)
        extendDrag();
    else
        dragTimer->stop();
}
