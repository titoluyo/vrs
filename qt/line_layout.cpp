#include "line_layout.h"
#include "selection_marks.h"
#include <QFontInfo>
#include <QPainter>
#include <QGlyphRun>
#include <iterator>
#include <limits>
#include <algorithm>

namespace {
constexpr int minimumTailStart = 256;
constexpr int shortRowLimit = 512;

// Solo cortar texto de izquierda a derecha sin controles de dirección.
bool independentWords(const QString &text) {
    for (qsizetype i = 0; i < text.size(); ++i) {
        const auto unit = text.at(i);
        char32_t ch = unit.unicode();
        if (unit.isHighSurrogate() && i + 1 < text.size() && text.at(i + 1).isLowSurrogate())
            ch = QChar::surrogateToUcs4(unit, text.at(++i));
        if (ch == '\t')
            continue;
        switch (QChar::direction(ch)) {
        case QChar::DirL: case QChar::DirEN: case QChar::DirES:
        case QChar::DirET: case QChar::DirCS: case QChar::DirWS:
        case QChar::DirON: case QChar::DirNSM:
            break;
        default:
            return false;
        }
    }
    return true;
}

// Dos espacios también permiten un corte sin separar un grafema.
bool breakAfterSpace(const QString &text, int i) {
    return text.at(i - 1) == ' ' && text.at(i) >= ' ' && text.at(i) <= '~';
}

// Buscar desde el final permite reutilizar el sufijo al escribir al principio.
std::vector<int> boundaries(const QString &text, bool plain) {
    const int length = int(text.size());
    std::vector<int> result{length};
    if (plain && length > 2048 && independentWords(text)) {
        // Una parada deja el origen del tramo siguiente en un múltiplo
        // exacto de la distancia de Qt. Solo después del último tabulador
        // es independiente de la cuadrícula un corte entre palabras.
        const auto lastTab = text.lastIndexOf('\t');
        for (int i = length - 512; i >= minimumTailStart; --i) {
            if (text.at(i - 1) == '\t' || (i > lastTab && breakAfterSpace(text, i))) {
                result.push_back(i);
                i -= 511;
            }
        }
        // Componer solo el comienzo de una fila recién visible. Conservar
        // los cortes del sufijo para poder reutilizar anchos tras una edición.
        // En filas con tabulaciones se conserva la cuadrícula completa.
        if (result.size() > 1 && lastTab < 0) {
            for (int i = 160; i >= 96; --i) {
                if (breakAfterSpace(text, i)) {
                    result.push_back(i);
                    break;
                }
            }
        }
    }
    return result;
}

std::shared_ptr<const QTextLayout> shape(const QString &text, const QFont &font,
        QPaintDevice *device, int tabWidth, const LineLayout::Formats &formats) {
    auto layout = std::make_shared<QTextLayout>(text, font, device);
    QTextOption option;
    option.setWrapMode(QTextOption::NoWrap);
    if (tabWidth > 0)
        option.setTabStopDistance(tabWidth);
    layout->setTextOption(option);
    layout->setFormats(formats);
    layout->setCacheEnabled(true);
    layout->beginLayout();
    auto line = layout->createLine();
    if (line.isValid())
        line.setLineWidth(1e7);
    layout->endLayout();
    return layout;
}
}

LineLayout::LineLayout(QString text, const QFont &font, QPaintDevice *device, int tabWidth,
                       const Formats &formats, SegmentCache &cache)
    : source(std::move(text)), ends(boundaries(source, formats.isEmpty())),
      font(font), device(device), cache(cache), tabWidth(tabWidth) {
    // Al volver a una página, reutilizar también las filas breves sin estilos.
    // El formato de la selección se aplica al pintar cada vista.
    const bool shortRow = formats.isEmpty() && !source.isEmpty() && source.size() <= shortRowLimit;
    if (ends.size() == 1 && !shortRow)
        first = shape(source, font, device, tabWidth, formats);
    else
        first = cached(0, ends.back());
    append(first->lineCount() ? first->lineAt(0).horizontalAdvance() : 0);
}

void LineLayout::append(qreal width) {
    segments.push_back({measured, ends.back(), advance});
    measured = ends.back();
    advance += width;
    ends.pop_back();
}

LineLayout::Layout LineLayout::cached(int start, int end) const {
    const auto part = source.mid(start, end - start);
    const int distance = part.contains('\t') ? tabWidth : 0;
    const auto key = qMakePair(part, distance);
    if (auto *saved = cache.object(key))
        return *saved;
    auto layout = shape(part, font, device, distance, {});
    // Compartir el presupuesto con los segmentos largos. Reservar el coste
    // de 512 unidades por fila completa para limitar su número a 128 por vista.
    const int cost = start == 0 && end == source.size() ? shortRowLimit : std::max(128, int(part.size()));
    cache.insert(key, new Layout(layout), cost);
    return layout;
}

LineLayout::Layout LineLayout::resolve(const Segment &s) const {
    return s.start == 0 ? first : cached(s.start, s.end);
}

// Medir por separado las palabras con caracteres suplementarios para
// reutilizarlas entre identificadores variables. Pintar siempre el segmento
// original: las fuentes de reserva también determinan la altura de selección.
qreal LineLayout::segmentWidth(int start, int end) const {
    // En una fuente proporcional el avance puede depender de las palabras
    // vecinas incluso si están separadas por un espacio.
    if (QStringView(source).sliced(start, end - start).contains('\t') ||
        !QFontInfo(font).fixedPitch())
        return cached(start, end)->lineAt(0).horizontalAdvance();
    if (auto *saved = cache.object({source.mid(start, end - start), 0}))
        return (*saved)->lineAt(0).horizontalAdvance();
    qreal width = 0;
    int group = start;
    int word = start;
    bool previous = false;
    bool supplementary = false;
    for (int i = start; i < end; ++i) {
        supplementary |= source.at(i).isHighSurrogate();
        if (i + 1 < end && (!breakAfterSpace(source, i + 1) || source.at(i + 1) == ' '))
            continue;
        if (word - group >= 6 && end - word >= 6 && supplementary != previous) {
            width += cached(group, word)->lineAt(0).horizontalAdvance();
            group = word;
        }
        previous = supplementary;
        word = i + 1;
        supplementary = false;
    }
    return width + cached(group, end)->lineAt(0).horizontalAdvance();
}

void LineLayout::reuseWidths(const LineLayout &previous) {
    // El primer segmento ya se compuso. Al editar al inicio puede cambiar
    // su longitud sin alterar los cortes siguientes, calculados desde el final.
    const auto &old = previous.segments;
    if (complete() || old.size() <= segments.size() || device != previous.device ||
        font != previous.font || tabWidth != previous.tabWidth || &cache != &previous.cache)
        return;
    const QStringView before(previous.source), after(source);
    for (size_t i = segments.size(); !complete() && i < old.size(); ++i) {
        const auto &part = old[i];
        const int length = ends.back() - measured;
        if (length != part.end - part.start ||
            after.sliced(measured, length) != before.sliced(part.start, length))
            break;
        const qreal right = i + 1 < old.size() ? old[i + 1].x : previous.advance;
        append(right - part.x);
    }
}

void LineLayout::extend() {
    if (!complete())
        append(segmentWidth(measured, ends.back()));
}

void LineLayout::cover(qreal right) {
    while (!complete() && advance <= right)
        extend();
}

const LineLayout::Segment &LineLayout::at(int column) {
    while (!complete() && column >= measured)
        extend();
    auto after = std::upper_bound(segments.begin(), segments.end(), std::max(0, column),
        [](int value, const Segment &item) { return value < item.start; });
    return *std::prev(after);
}

qreal LineLayout::cursorToX(int column) {
    const auto &s = at(column);
    const auto layout = resolve(s);
    return s.x + (layout->lineCount() ? layout->lineAt(0).cursorToX(column - s.start) : 0);
}

QPair<int, int> LineLayout::characterEdges(int column) {
    const auto &s = at(column);
    const auto layout = resolve(s);
    const int offset = column - s.start;
    const int next = layout->nextCursorPosition(offset);
    if (offset >= next || !layout->lineCount()) {
        const int x = qRound(cursorToX(column));
        return {x, x};
    }
    const auto line = layout->lineAt(0);
    const qreal leading = line.cursorToX(offset);
    const qreal after = line.cursorToX(next);
    // En un cambio de dirección, dos posiciones de inserción consecutivas
    // pueden delimitar otro carácter o toda la secuencia bidireccional.
    if (line.cursorToX(offset, QTextLine::Trailing) != after) {
        QRectF bounds;
        for (const auto &run : line.glyphRuns(offset, next - offset))
            bounds |= run.boundingRect();
        if (!bounds.isEmpty())
            return {qRound(s.x + bounds.left()), qRound(s.x + bounds.right())};
    }
    return {qRound(s.x + std::min(leading, after)), qRound(s.x + std::max(leading, after))};
}

int LineLayout::nextCursorPosition(int column) {
    const auto &s = at(column);
    const auto layout = resolve(s);
    return s.start + layout->nextCursorPosition(column - s.start);
}

int LineLayout::xToCursor(qreal x, QTextLine::CursorPosition mode) {
    cover(x);
    auto after = std::upper_bound(segments.begin(), segments.end(), std::max(qreal(0), x),
        [](qreal value, const Segment &item) { return value < item.x; });
    const auto &s = *std::prev(after);
    // Qt incluye el borde derecho en el carácter de tabulación. El punto
    // de inserción en ese mismo píxel sí corresponde al tramo siguiente.
    if (mode == QTextLine::CursorOnCharacter && x == s.x && s.start > 0 &&
        source.at(s.start - 1) == '\t')
        return s.start - 1;
    const auto layout = resolve(s);
    return s.start + (layout->lineCount() ? layout->lineAt(0).xToCursor(x - s.x, mode) : 0);
}

std::unique_ptr<LineLayout> LineLayout::replacing(int start, int end, const QString &text, int tabWidth) const {
    // Solo las líneas sin segmentar tienen formatos. Mantener el color de
    // los dos fragmentos de un token si el IME se inserta dentro de él.
    Formats mapped;
    for (const auto &range : first->formats()) {
        const int last = range.start + range.length;
        if (range.start < start)
            mapped.append({range.start, std::min(last, start) - range.start, range.format});
        if (last > end) {
            const int from = std::max(range.start, end);
            mapped.append({from - end + start + int(text.size()), last - from, range.format});
        }
    }
    auto line = source;
    line.replace(start, end - start, text);
    return std::make_unique<LineLayout>(std::move(line), font, device, tabWidth, mapped, cache);
}

void LineLayout::draw(QPainter *painter, QPointF origin, const Formats &selection,
                      QColor marks, int rowHeight) {
    const auto paint = [&](const Layout &layout, QPointF at, const Formats &ranges) {
        // Un tramo indivisible con formatos o bidi puede medir varios MiB.
        // Evitar búsquedas de cursor cuadráticas solo para decorar esos casos.
        constexpr int maxDecoratedSegment = 8192;
        if ((!marks.isValid() && !rowHeight) || ranges.isEmpty() || layout->text().size() > maxDecoratedSegment ||
            !layout->lineCount()) {
            layout->draw(painter, at, ranges);
            return;
        }
        const bool ordered = independentWords(layout->text());
        // El fondo de Qt puede ser más bajo que la fila. En bidi los dos
        // extremos lógicos no siempre encierran la selección en pantalla.
        const auto line = layout->lineAt(0);
        if (ordered && rowHeight > line.height()) {
            for (const auto &range : ranges) {
                const auto x = line.cursorToX(range.start);
                const auto end = line.cursorToX(range.start + range.length);
                painter->fillRect(QRectF(at.x() + x, at.y(), end - x, rowHeight),
                                  range.format.background());
            }
        }
        layout->draw(painter, at, ranges);
        if (!marks.isValid())
            return;
        for (const auto &range : ranges)
            drawSelectionMarks(*painter, *layout, at, range, marks, ordered);
    };
    if (complete() && segments.size() == 1) {
        paint(first, origin, selection);
        return;
    }
    const auto clip = painter->clipBoundingRect().translated(-origin);
    const auto padding = painter->fontMetrics().maxWidth();
    cover(painter->hasClipping() ? clip.right() + padding : std::numeric_limits<qreal>::max());
    auto fromSegment = segments.begin();
    if (painter->hasClipping()) {
        if (advance < clip.left() - padding)
            return;
        // Saltar las columnas ocultas sin recuperar sus glifos de la caché.
        fromSegment = std::lower_bound(segments.begin(), segments.end(), clip.left() - padding,
            [](const Segment &item, qreal x) { return item.x < x; });
        if (fromSegment != segments.begin())
            --fromSegment;
    }
    for (auto it = fromSegment; it != segments.end(); ++it) {
        const auto &s = *it;
        if (painter->hasClipping() && s.x > clip.right() + padding)
            break;
        const auto layout = resolve(s);
        Formats local;
        for (const auto &range : selection) {
            const int from = std::max(range.start, s.start);
            const int to = std::min(range.start + range.length, s.end);
            if (from < to)
                local.append({from - s.start, to - from, range.format});
        }
        paint(layout, origin + QPointF(s.x, 0), local);
    }
}

void LineLayout::drawCursor(QPainter *painter, QPointF origin, int column, int width) {
    // Qt toma la altura del carácter anterior en el límite entre tramos.
    const auto &s = at(column > 0 ? column - 1 : 0);
    const auto layout = resolve(s);
    layout->drawCursor(painter, origin + QPointF(s.x, 0), column - s.start, width);
}
