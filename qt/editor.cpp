#include "editor.h"
#include "editor_font.h"
#include "window.h"
#include "controls.h"
#include <QTimer>
#include <QElapsedTimer>
#include <QClipboard>
#include <QGuiApplication>
#include <QKeyEvent>
#include <QPainter>
#include <QScrollBar>
#include <algorithm>
#include <limits>
#include <tuple>

namespace {
constexpr int numberInset = 19;
constexpr int numberGap = 26;

int bounded(size_t value) {
    return int(std::min(value, size_t(std::numeric_limits<int>::max())));
}

auto location(vrs::Point point) {
    return std::make_pair(point.row, point.column);
}
}

Editor::Editor(Window &window, vrs::Session &session, size_t token)
    : dragTimer(new QTimer(this)), owner(window), model(session), id(token), widthTimer(new QTimer(this)) {
    dragTimer->setInterval(38);
    connect(dragTimer, &QTimer::timeout, this, &Editor::scrollDrag);
    widthTimer->setSingleShot(true);
    connect(widthTimer, &QTimer::timeout, this, &Editor::measureWidths);
    setFont(editorFont());
    setFocusPolicy(Qt::StrongFocus);
    setAttribute(Qt::WA_InputMethodEnabled);
    setFrameShape(QFrame::NoFrame);
    // paintEvent cubre también el margen y el documento vacío con un fondo opaco.
    viewport()->setAttribute(Qt::WA_OpaquePaintEvent);
    // El margen cero alinea la pista con el control. De otro modo Qt
    // reserva espacio para flechas ocultas al calcular el arrastre.
    for (auto *bar : {verticalScrollBar(), horizontalScrollBar()})
        bar->setStyleSheet("QScrollBar {margin:0; scrollbar-leftclick-absolute-position:1;}"
                           "QScrollBar:vertical {border-top:1px solid #1f1f1f; border-bottom:1px solid #252526;}"
                           "QScrollBar::handle {border-radius:4px;}"
                           "QScrollBar::handle:hover {background:#4f4f4f;}");
    setAccessibleName(tr("Editor de texto"));
    setObjectName("editor-" + QString::number(qulonglong(token)));
    if (QGuiApplication::clipboard()->supportsSelection()) {
        primaryTimer = new QTimer(this);
        primaryTimer->setSingleShot(true);
        connect(primaryTimer, &QTimer::timeout, this, [this] {
            if (active && hasFocus() && isVisible() && !composing())
                owner.publishPrimary(id);
        });
    }
}

void Editor::retire() {
    retired = true;
    cancelMouseSelection();
    active = false;
    // hide() enviaría el foco al siguiente control de la ventana hasta
    // que el grupo termine de preparar la nueva vista. Limpiar también
    // el destino recordado por la ventana aunque hasFocus() sea falso.
    clearFocus();
    hide();
    setEnabled(false);
    setAccessibleName({});
    widthTimer->stop();
    if (primaryTimer)
        primaryTimer->stop();
    context.reset();
    clearPreedit();
    previewRow = -1;
    editedRow = {};
    layouts.clear();
    cache.clear();
    maxWidth = 0;
    verifyText = false;
}

void Editor::resume() {
    retired = false;
    synchronizedOnce = false;
    setEnabled(true);
}

int Editor::tabWidth() const {
    return fontMetrics().horizontalAdvance(QString(tabColumns, QLatin1Char(' ')));
}

int Editor::step() const { return std::max(19, fontMetrics().height()); }
int Editor::gutter() const {
    return std::max(70, fontMetrics().horizontalAdvance(QString::number(rows)) + numberInset + numberGap);
}
bool Editor::onLineNumber(QPoint pixel) const {
    if (pixel.x() < numberInset || pixel.x() >= gutter() - numberGap)
        return false;
    const auto offset = viewportScroll();
    const int y = pixel.y() - textTop + offset.clipped;
    return y >= 0 && y / step() < rows - offset.row;
}

int Editor::pageSize() const { return std::max(1, (viewport()->height() - textTop) / step()); }

void Editor::sync(const vrs::Pane &pane, bool reveal, bool tick) {
    const auto &state = pane.state;
    const auto previous = revision;
    const bool changed = previous != state.revision;
    const bool moved = location(head) != location(pane.head) || location(anchor) != location(pane.anchor);
    const auto palette = model.colors();
    const bool rust = labelOf(pane.language) == "rust";
    const bool widthChanged = tabColumns != bounded(pane.tab_size);
    if (widthChanged) {
        tabColumns = bounded(pane.tab_size);
        cache.clear();
    }
    const bool styleChanged = widthChanged || colors.version != palette.version || rustSource != rust;
    if (changed || !pane.active)
        cancelMouseSelection();
    if (changed || moved || !pane.active) {
        lineAnchor.reset();
        context.reset();
        clearPreedit();
    }
    if (changed || styleChanged) {
        editedRow = {};
        preeditLine.reset();
        rustSource = rust;
        // Un cambio anterior puede alterar también el resaltado de las filas siguientes.
        if (styleChanged || rust)
            layouts.clear();
        // Solo el contenido medido determina el ancho del documento.
        maxWidth = 0;
        if (layouts.empty()) {
            verifyText = false;
        } else if (!verifyText) {
            const auto update = model.row_update(id, previous);
            verifyText = !update.single;
            if (update.single) {
                editedRow = layouts.extract(bounded(update.row));
                if (!isVisible())
                    editedRow = {};
                for (const auto &entry : layouts)
                    maxWidth = std::max(maxWidth, qCeil(entry.second->width()));
            }
        }
        revision = state.revision;
    }
    colors = palette;
    head = pane.head;
    anchor = pane.anchor;
    // Omitir la restauración inicial de la selección al cambiar de pestaña.
    if (primaryTimer && (!pane.active || moved)) {
        primaryTimer->stop();
        if (active && pane.active && location(anchor) != location(head))
            primaryTimer->start(100);
    }
    const bool initial = !synchronizedOnce;
    const bool redraw = !tick || initial || reveal || changed || moved || styleChanged ||
                        active != pane.active || blank != pane.blank;
    active = pane.active;
    blank = pane.blank;
    const int oldRows = rows;
    const int oldMargin = gutter();
    rows = bounded(state.lines);
    if (oldRows != rows && !layouts.empty() && layouts.rbegin()->first >= rows)
        layouts.erase(layouts.lower_bound(rows), layouts.end());
    updateRange(!widthChanged);
    if (active && reveal)
        showCursor();
    // El índice puede crecer sin cambiar el texto visible. Incluir las
    // filas parciales de ambos extremos y los cambios de ancho del margen.
    if (redraw || rows < oldRows || (rows > oldRows &&
            (oldRows - viewportScroll().row <= pageSize() + 1 || gutter() != oldMargin)))
        viewport()->update();
    synchronizedOnce = true;
    notifyAccessibility(initial ? revision : previous, moved);
    if ((changed || moved || widthChanged) && !applyingIme)
        updateInputContext();
}

void Editor::updateRange(bool keepLeft) {
    const auto offset = viewportScroll();
    grid = VerticalGrid(rows, step());
    auto *bar = verticalScrollBar();
    bar->setSingleStep(grid.singleStep());
    bar->setPageStep(grid.pageStep(viewport()->height() - textTop));
    bar->setRange(0, rows <= pageSize() ? 0 : grid.maximum());
    bar->setValue(grid.position(offset.row, offset.clipped));
    const int width = std::max(1, viewport()->width() - gutter() - 8);
    horizontalScrollBar()->setPageStep(width);
    // Evitar que Qt recorte el desplazamiento mientras se recompone la fila.
    // El límite provisional no debe sobrevivir a la medición del texto.
    const int extent = preeditOrigin && preeditLine
        ? std::max(maxWidth, qCeil(preeditLine->width())) : maxWidth;
    horizontalScrollBar()->setRange(0, std::max(keepLeft ? offset.left : 0, extent - width));
}

// Ampliar la barra horizontal sin componer todas las columnas en una pulsación.
void Editor::measureWidths() {
    if (!isVisible() || verifyText)
        return;
    QElapsedTimer budget;
    budget.start();
    const auto previous = maxWidth;
    for (const auto &entry : layouts) {
        auto &line = *entry.second;
        while (!line.complete() && budget.elapsed() < 2)
            line.extend();
        maxWidth = std::max(maxWidth, qCeil(line.width()));
        if (!line.complete()) {
            widthTimer->start(8);
            break;
        }
    }
    if (previous != maxWidth || !widthTimer->isActive())
        updateRange(widthTimer->isActive());
}

void Editor::resizeEvent(QResizeEvent *event) {
    QAbstractScrollArea::resizeEvent(event);
    updateRange(widthTimer->isActive());
    revealPreedit();
}

void Editor::scrollContentsBy(int, int) { viewport()->update(); }

void Editor::refreshMetrics() {
    const auto scroll = viewportScroll();
    const int row = bounded(head.row);
    const auto line = layouts.find(row);
    const int column = bounded(head.column);
    bool reveal = false;
    if (!verifyText && line != layouts.end() && line->second->measuredThrough(column)
        && row >= scroll.row && row - scroll.row < pageSize()) {
        const int x = qRound(line->second->cursorToX(column)) - scroll.left;
        reveal = x >= 0 && x <= horizontalScrollBar()->pageStep();
    }
    layouts.clear();
    editedRow = {};
    preeditLine.reset();
    cache.clear();
    maxWidth = 0;
    updateRange();
    if (isVisible()) {
        if (scroll.left)
            restoreScroll(scroll);
        if (composing())
            revealPreedit();
        else if (reveal)
            showCursor();
        viewport()->update();
    }
}

bool Editor::event(QEvent *event) {
    // Una vista activa puede conservar su selección mientras otro control
    // tiene el teclado. Descartar envíos tardíos antes de tocar la preedición
    // o el portapapeles. Consumir la tecla evita propagarla a la ventana.
    if ((event->type() == QEvent::KeyPress || event->type() == QEvent::InputMethod)
        && owner.focusWidget() != this) {
        event->setAccepted(event->type() == QEvent::KeyPress);
        return true;
    }
    if (event->type() == QEvent::ShortcutOverride) {
        auto *key = static_cast<QKeyEvent *>(event);
        // El resolvedor también decide si salir durante una secuencia.
        // Durante la composición solo el método de entrada recibe la tecla.
        if (key->modifiers() != Qt::AltModifier) {
            event->accept();
            return true;
        }
    }
    if (event->type() == QEvent::FocusOut || event->type() == QEvent::KeyPress ||
        event->type() == QEvent::Hide || event->type() == QEvent::WindowDeactivate ||
        event->type() == QEvent::InputMethod)
        cancelMouseSelection();
    if (event->type() == QEvent::FocusOut)
        clearPreedit();
    if (event->type() == QEvent::FocusIn || event->type() == QEvent::FocusOut)
        viewport()->update();
    switch (event->type()) {
    case QEvent::FontChange:
    case QEvent::ScreenChangeInternal:
#if QT_VERSION >= QT_VERSION_CHECK(6, 6, 0)
    case QEvent::DevicePixelRatioChange:
#endif
        refreshMetrics();
        break;
    default: break;
    }
    if (event->type() == QEvent::KeyPress && !retired) {
        auto *key = static_cast<QKeyEvent *>(event);
        if (!preedit.isEmpty()) {
            if (key->key() == Qt::Key_Escape) {
                clearPreedit();
                viewport()->update();
            }
            key->accept();
            return true;
        }
        if (owner.press(*this, *key)) {
            key->accept();
            return true;
        }
    }
    return QAbstractScrollArea::event(event);
}

void Editor::prepare() {
    if (retired)
        return;
    const auto offset = viewportScroll();
    const int first = offset.row;
    const int visible = (viewport()->height() - textTop + offset.clipped + step() - 1) / step();
    const int end = first + std::min(rows - first, std::max(1, visible));
    layouts.erase(layouts.begin(), layouts.lower_bound(first));
    layouts.erase(layouts.lower_bound(end), layouts.end());
    if (editedRow && (editedRow.key() < first || editedRow.key() >= end))
        editedRow = {};
    const auto schedule = [this] {
        const bool pending = std::any_of(layouts.begin(), layouts.end(),
            [](const auto &item) { return !item.second->complete(); });
        if (pending && !widthTimer->isActive())
            widthTimer->start(8);
        return pending;
    };
    if (verifyText || layouts.empty()) {
        loadRows(first, end);
    } else {
        // Al editar pueden quedar huecos entre las filas conservadas.
        // Las inserciones en el mapa mantienen válidos sus iteradores.
        if (int(layouts.size()) == end - first) {
            schedule();
            return;
        }
        int next = first;
        for (const auto &entry : layouts) {
            if (next < entry.first)
                loadRows(next, entry.first);
            next = entry.first + 1;
        }
        if (next < end)
            loadRows(next, end);
    }
    verifyText = false;
    updateRange(schedule());
}

void Editor::loadRows(int first, int end) {
    const auto lines = model.visible(id, size_t(first), size_t(end - first));
    vrs::Highlights syntax{};
    if (rustSource)
        syntax = model.highlights(id, size_t(first), size_t(end - first));
    if (syntax.pending && !retrySyntax) {
        retrySyntax = true;
        QTimer::singleShot(8, this, [this] {
            retrySyntax = false;
            preeditLine.reset();
            layouts.clear();
            viewport()->update();
        });
    }
    size_t index = 0;
    int row = first;
    for (const auto &line : lines) {
        while (index < syntax.spans.size() && syntax.spans[index].row < size_t(row))
            ++index;
        const auto existing = layouts.find(row);
        if (verifyText || existing == layouts.end()) {
            auto text = QString::fromUtf8(line.data(), qsizetype(line.size()));
            if (existing != layouts.end() && existing->second->text() == text) {
                maxWidth = std::max(maxWidth, qCeil(existing->second->width()));
                ++row;
                continue;
            }
            QList<QTextLayout::FormatRange> formats;
            while (index < syntax.spans.size() && syntax.spans[index].row == size_t(row)) {
                const auto &span = syntax.spans[index++];
                QTextCharFormat format;
                format.setForeground(QColor::fromRgb(span.rgb));
                formats.append({bounded(span.start), bounded(span.length), format});
            }
            auto layout = std::make_unique<LineLayout>(std::move(text), font(), viewport(),
                                                       tabWidth(), formats, cache);
            if (editedRow && editedRow.key() == row) {
                layout->reuseWidths(*editedRow.mapped());
                editedRow = {};
            }
            maxWidth = std::max(maxWidth, qCeil(layout->width()));
            layouts.insert_or_assign(row, std::move(layout));
        }
        ++row;
    }
}

EditorScroll Editor::viewportScroll() const {
    const int value = verticalScrollBar()->value();
    return {horizontalScrollBar()->value(), grid.first(value), grid.clipped(value)};
}

EditorScroll Editor::scrollPosition() const {
    // Al guardar una vista, omitir el desplazamiento provisional del IME.
    return preeditOrigin.value_or(viewportScroll());
}

int Editor::rowTop(int row) const {
    const auto offset = viewportScroll();
    return (row - offset.row) * step() + textTop - offset.clipped;
}

void Editor::restoreScroll(EditorScroll offset) {
    verticalScrollBar()->setValue(grid.position(offset.row, offset.clipped));
    // El ancho depende de las filas visibles, incluidas las recién recuperadas.
    prepare();
    if (offset.left > horizontalScrollBar()->maximum()) {
        const auto right = qreal(offset.left) + horizontalScrollBar()->pageStep();
        for (const auto &entry : layouts) {
            entry.second->cover(right);
            maxWidth = std::max(maxWidth, qCeil(entry.second->width()));
            if (maxWidth >= right)
                break;
        }
        updateRange();
    }
    horizontalScrollBar()->setValue(offset.left);
}

void Editor::previewLine(vrs::Point target) {
    previewRow = bounded(target.row);
    revealText(target, target);
    viewport()->update();
}

void Editor::clearLinePreview() {
    previewRow = -1;
    viewport()->update();
}

void Editor::showCursor() {
    revealText(head, head);
}

void Editor::revealText(vrs::Point start, vrs::Point end) {
    // Cuando no cabe el intervalo completo, priorizar el inicio.
    const auto reveal = [](QScrollBar *bar, int first, int last) {
        const int page = bar->pageStep();
        if (std::max(first, last) - std::min(first, last) >= page)
            last = first;
        if (first > last)
            std::swap(first, last);
        if (first < bar->value() || last - bar->value() >= page)
            bar->setValue(std::max(0, first - (page - (last - first)) / 2));
    };
    const int row = bounded(start.row);
    auto *bar = verticalScrollBar();
    bar->setValue(grid.reveal(bar->value(), row, bounded(end.row),
                               viewport()->height() - textTop, row == previewRow));
    prepare();
    auto item = layouts.find(row);
    if (item == layouts.end())
        return;
    auto &line = *item->second;
    const int x = qRound(line.cursorToX(bounded(start.column)));
    int other = x;
    if (start.row == end.row && start.column < end.column) {
        // No componer una línea entera para un intervalo más ancho que la vista.
        const int column = bounded(end.column);
        if (!line.measuredThrough(column))
            line.cover(qreal(x) + horizontalScrollBar()->pageStep());
        if (line.measuredThrough(column))
            other = qRound(line.cursorToX(column));
    }
    if (line.width() > maxWidth) {
        maxWidth = qCeil(line.width());
        updateRange(widthTimer->isActive());
    }
    reveal(horizontalScrollBar(), x, other);
}

void Editor::paintEvent(QPaintEvent *) {
    prepare();
    QPainter painter(viewport());
    painter.fillRect(viewport()->rect(), QColor::fromRgb(colors.background));
    if (blank && preedit.isEmpty()) {
        auto mark = font();
        mark.setPixelSize(std::min(viewport()->width(), viewport()->height()) / 4 + 1);
        mark.setBold(true);
        painter.setFont(mark);
        painter.setPen(QColor("#151515"));
        painter.drawText(viewport()->rect(), Qt::AlignCenter, "V");
        return;
    }
    const int margin = gutter();
    const QFontMetricsF metrics(fontMetrics());
    const int left = margin - horizontalScrollBar()->value();
    // El grupo puede seguir activo mientras el teclado está en otra vista.
    const bool focused = active && hasFocus();
    auto start = anchor, end = head;
    if (location(start) > location(end))
        std::swap(start, end);
    for (const auto &[row, layout] : layouts) {
        const int y = rowTop(row);
        const bool current = size_t(row) == head.row;
        const bool caret = active && current;
        if (row == previewRow) {
            painter.fillRect(QRect(margin, y, viewport()->width() - margin, step()),
                             QColor::fromRgb(colors.line_border));
        } else if (current && location(start) == location(end)) {
            const QRect rect(margin + 1, y, std::max(1, viewport()->width() - margin - 2), step() - 2);
            painter.fillRect(rect, QColor::fromRgb(colors.line_background));
            painter.setPen(QPen(QColor::fromRgb(colors.line_border), 2));
            painter.drawRect(rect);
        }
        painter.setPen(QColor::fromRgb(current ? colors.active_gutter : colors.gutter));
        const auto number = QString::number(row + 1);
        // Alinear las unidades sin redondear cada etiqueta. Si la anchura
        // entera del margen se queda corta, respetar el borde izquierdo.
        const auto x = std::max<qreal>(numberInset, margin - numberGap - metrics.horizontalAdvance(number));
        painter.drawText(QPointF(x, y + fontMetrics().ascent()), number);
        painter.save();
        // Una fuente de sustitución puede superar la altura de la cuadrícula.
        // Respetar la misma fila que usan el ratón y el lector de pantalla.
        painter.setClipRect(margin, y, viewport()->width(), step());
        painter.setPen(QColor::fromRgb(colors.foreground));
        if (caret && composing()) {
            drawPreedit(painter, QPointF(left, y), *layout);
            painter.restore();
            continue;
        }
        QList<QTextLayout::FormatRange> selection;
        if (size_t(row) >= start.row && size_t(row) <= end.row && location(start) != location(end)) {
            const int from = size_t(row) == start.row ? bounded(start.column) : 0;
            const int to = size_t(row) == end.row ? bounded(end.column) : int(layout->text().size());
            QTextCharFormat format;
            format.setBackground(QColor::fromRgb(focused ? colors.selection : colors.inactive_selection));
            if (colors.override_selection_foreground)
                format.setForeground(QColor::fromRgb(colors.selection_foreground));
            selection.append({from, to - from, format});
            if (size_t(row) < end.row && layout->complete()) {
                const auto x = layout->cursorToX(to);
                painter.fillRect(QRectF(left + x, y, fontMetrics().averageCharWidth(), step()), format.background());
            }
        }
        QColor marks;
        if (!selection.isEmpty()) {
            marks = QColor::fromRgb(colors.override_selection_foreground
                                    ? colors.selection_foreground : colors.foreground);
            marks.setAlpha(colors.override_selection_foreground ? 160 : 45);
        }
        layout->draw(&painter, QPointF(left, y), selection, marks, step());
        if (current && focused) {
            painter.setPen(QColor::fromRgb(colors.cursor));
            layout->drawCursor(&painter, QPointF(left, y), bounded(head.column), cursorWidth);
        }
        painter.restore();
    }
}

vrs::Point Editor::hit(QPoint position, QTextLine::CursorPosition mode) {
    prepare();
    const auto offset = viewportScroll();
    const int y = std::clamp(position.y(), 0, std::max(0, viewport()->height() - 1));
    const int delta = std::max(0, y - textTop + offset.clipped) / step();
    if (delta >= rows - offset.row) {
        const auto last = layouts.find(rows - 1);
        return last == layouts.end() ? head : vrs::Point{size_t(rows - 1), size_t(last->second->text().size())};
    }
    const int row = offset.row + delta;
    auto it = layouts.find(row);
    if (it == layouts.end())
        return head;
    const int x = position.x() - gutter() + horizontalScrollBar()->value();
    // Partir del centro del píxel tanto para la consulta accesible del
    // carácter como para buscar el punto de inserción más cercano.
    const int column = it->second->xToCursor(x + 0.5, mode);
    return {size_t(row), size_t(column)};
}
