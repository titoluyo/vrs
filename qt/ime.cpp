#include "editor.h"
#include "window.h"
#include "controls.h"
#include <QGuiApplication>
#include <QInputMethod>
#include <QInputMethodEvent>
#include <QPainter>
#include <QScrollBar>
#include <QScopedValueRollback>
#include <limits>
#include <algorithm>

// El método de entrada consulta texto, cursor y ancla por separado.
// Compartir el contexto de la vista hasta el siguiente movimiento o edición.
const vrs::InputContext &Editor::inputContext() const {
    if (!context)
        context.emplace(model.input_context(id));
    return *context;
}

void Editor::updateInputContext(bool replaced) {
    if (!active || !hasFocus())
        return;
    const auto previous = imeCursor;
    const bool invalidated = !context;
    auto *method = QGuiApplication::inputMethod();
    method->update(Qt::ImQueryInput);
    // Qt Wayland v3 puede dejar el texto sin publicar si el rectángulo
    // no cambia o el IME reemplaza texto. Confirmar solo el contexto nuevo
    // una vez terminada la composición, sin interrumpir otra preedición.
    if (invalidated && context && !composing() && (replaced || previous == imeCursor)
        && QGuiApplication::platformName().startsWith("wayland"))
        method->commit();
}

void Editor::publishInputFocus(QObject *object) {
    // Qt Wayland v3 activa el IME al recibir el foco, pero solo confirma si
    // cambia el rectángulo del cursor. Dos pestañas pueden compartirlo y la
    // primera tecla llegaría sin componer. Qt avisa tras preparar el contexto.
    if (object == this && active && !composing()
        && QGuiApplication::platformName().startsWith("wayland"))
        QGuiApplication::inputMethod()->commit();
}

void Editor::clearPreedit() {
    preedit.clear();
    preeditLine.reset();
    if (preeditOrigin) {
        const auto origin = *preeditOrigin;
        preeditOrigin.reset();
        verticalScrollBar()->setValue(grid.position(origin.row, origin.clipped));
        horizontalScrollBar()->setValue(origin.left);
        updateRange();
    }
}

void Editor::revealPreedit() {
    if (!composing() || head.row >= size_t(rows))
        return;
    // Preparar solo las filas visibles después de revelar la de composición.
    const auto origin = scrollPosition();
    auto *vertical = verticalScrollBar();
    const int row = int(head.row);
    const int top = grid.reveal(vertical->value(), row, row, viewport()->height() - textTop, false);
    if (top != vertical->value()) {
        preeditOrigin = origin;
        vertical->setValue(top);
    }
    prepare();
    const auto found = layouts.find(int(head.row));
    if (found == layouts.end())
        return;
    auto &line = preview(*found->second);
    const int x = qRound(line.cursorToX(preeditStart() + preeditCursor));
    auto *bar = horizontalScrollBar();
    // El candidato y su cursor cambian sin mover la selección de Rust.
    // Partir del encuadre original evita acumular desplazamiento entre candidatos.
    const int left = origin.left;
    const int next = std::clamp(left, x - bar->pageStep(), x);
    if (next != left || preeditOrigin) {
        preeditOrigin = origin;
        updateRange();
        bar->setValue(next);
    }
}

int Editor::preeditStart() const {
    return int(anchor.row == head.row ? std::min(anchor.column, head.column) : head.column);
}

LineLayout &Editor::preview(LineLayout &source) {
    if (!preeditLine) {
        // El documento y su historial conservan la selección hasta confirmar.
        const auto end = anchor.row == head.row ? std::max(anchor.column, head.column) : head.column;
        preeditLine = source.replacing(preeditStart(), int(end), preedit, tabWidth());
    }
    return *preeditLine;
}

void Editor::drawPreedit(QPainter &painter, QPointF origin, LineLayout &source) {
    auto &line = preview(source);
    QTextCharFormat format;
    format.setFontUnderline(true);
    line.draw(&painter, origin, {{preeditStart(), int(preedit.size()), format}});
    if (showPreeditCursor) {
        painter.setPen(QColor::fromRgb(colors.cursor));
        line.drawCursor(&painter, origin, preeditStart() + preeditCursor, preeditWidth);
    }
}

QRect Editor::textRect(vrs::Point point, QTextLine::CursorPosition mode) {
    if (point.row >= size_t(rows))
        return {};
    prepare();
    const auto found = layouts.find(int(point.row));
    if (found == layouts.end())
        return {};
    auto &layout = *found->second;
    int x, width = cursorWidth;
    if (mode == QTextLine::CursorOnCharacter) {
        const auto edges = layout.characterEdges(int(point.column));
        x = edges.first;
        width = std::max(1, edges.second - x);
    } else if (composing()) {
        width = preeditWidth;
        x = qRound(preview(layout).cursorToX(preeditStart() + preeditCursor));
    } else {
        x = qRound(layout.cursorToX(int(point.column)));
    }
    const auto pos = viewport()->mapTo(this, QPoint(gutter() + x - horizontalScrollBar()->value(),
        rowTop(int(point.row))));
    return QRect(pos, QSize(width, step()));
}

QVariant Editor::inputMethodQuery(Qt::InputMethodQuery query) const {
    if (retired)
        return {};
    try {
        switch (query) {
        case Qt::ImEnabled: return active;
        case Qt::ImCursorRectangle:
            imeCursor = const_cast<Editor *>(this)->textRect(head, QTextLine::CursorBetweenCharacters);
            return imeCursor;
        case Qt::ImCursorPosition: return int(inputContext().cursor);
        case Qt::ImAnchorPosition: return int(inputContext().anchor);
        case Qt::ImAbsolutePosition: return int(model.offsets(id).head);
        case Qt::ImCurrentSelection: return labelOf(model.selected(id));
        case Qt::ImSurroundingText: return labelOf(inputContext().text);
        default: break;
        }
    } catch (const std::exception &) {
        // Una consulta tardía del sistema puede llegar después de cerrar la vista.
        return {};
    }
    return QAbstractScrollArea::inputMethodQuery(query);
}

void Editor::inputMethodEvent(QInputMethodEvent *event) {
    if (!active) {
        event->ignore();
        return;
    }
    if (preedit.isEmpty() && !event->preeditString().isEmpty())
        owner.beginComposition();
    const auto commit = event->commitString();
    const bool replaced = event->replacementLength() || event->replacementStart();
    if (replaced || !commit.isEmpty() || event->preeditString().isEmpty())
        clearPreedit();
    else
        preeditLine.reset();
    QScopedValueRollback<bool> applying(applyingIme, true);
    if (replaced) {
        try {
            auto offsets = model.offsets(id);
            const auto start = qint64(std::min(offsets.anchor, offsets.head)) + event->replacementStart();
            const auto end = start + event->replacementLength();
            if (start < 0 || end < start || end > std::numeric_limits<int>::max()) {
                event->ignore();
                viewport()->update();
                return;
            }
            owner.apply(id, int(start), int(end), true, commit);
        } catch (const std::exception &) {
            event->ignore();
            return;
        }
    } else if (!commit.isEmpty()) {
        owner.commit(id, commit);
    }
    preedit = event->preeditString();
    preeditCursor = int(preedit.size());
    showPreeditCursor = true;
    for (const auto &attr : event->attributes()) {
        if (attr.type == QInputMethodEvent::Cursor) {
            preeditCursor = std::clamp(attr.start, 0, int(preedit.size()));
            showPreeditCursor = attr.length != 0;
        }
    }
    revealPreedit();
    event->accept();
    viewport()->update();
    updateInputContext(replaced);
}
