#pragma once
#include <QPainter>
#include <QPainterPath>
#include <QTextLayout>
#include <algorithm>

// El texto, la composición de glifos y las posiciones accesibles siguen
// siendo los de la línea original. Trabajar solo con el tramo que se pintó.
inline void drawSelectionMarks(QPainter &painter, const QTextLayout &layout, QPointF origin,
                               const QTextLayout::FormatRange &range, QColor ink, bool ordered) {
    const auto text = layout.text();
    int from = std::max(0, range.start);
    int to = std::min(int(text.size()), range.start + range.length);
    if (from >= to || !layout.lineCount())
        return;
    const auto line = layout.lineAt(0);
    const auto clip = painter.clipBoundingRect().translated(-origin);
    // Los extremos visibles solo delimitan un intervalo lógico si el texto es unidireccional.
    if (ordered && painter.hasClipping() && (clip.left() > 0 || clip.right() < line.horizontalAdvance())) {
        if (clip.left() >= line.horizontalAdvance() || clip.right() <= 0)
            return;
        const auto left = line.xToCursor(clip.left(), QTextLine::CursorOnCharacter);
        const auto right = line.xToCursor(clip.right(), QTextLine::CursorOnCharacter);
        from = std::max(from, std::min(left, right));
        const auto last = std::max(left, right);
        if (last < to)
            to = last + 1;
        if (from >= to)
            return;
    }
    const qreal center = origin.y() + painter.fontMetrics().height() / 2 + 0.5;
    QList<QPointF> dots;
    QPainterPath arrows;
    for (int column = from; column < to; ++column) {
        const auto ch = text.at(column);
        if (ch != ' ' && ch != '\t')
            continue;
        if (!layout.isValidCursorPosition(column) || !layout.isValidCursorPosition(column + 1))
            continue;
        const auto x = line.cursorToX(column);
        if (ch == ' ') {
            const auto edge = line.cursorToX(column, QTextLine::Trailing);
            dots.append(QPointF(qFloor(origin.x() + (x + edge) / 2) + 0.5, center));
            continue;
        }
        // La flecha ocupa la primera celda del salto.
        const qreal next = line.cursorToX(column + 1);
        const qreal width = qAbs(next - x);
        if (width <= 1)
            continue;
        const qreal start = qRound(origin.x() + std::min(x, next)) + 0.5;
        const qreal tip = start + std::min<qreal>(7, width - 1);
        const qreal wing = std::min<qreal>(2.5, (tip - start) / 2);
        arrows.moveTo(start, center);
        arrows.lineTo(tip, center);
        arrows.moveTo(tip - wing, center - wing);
        arrows.lineTo(tip, center);
        arrows.lineTo(tip - wing, center + wing);
    }
    if (dots.isEmpty() && arrows.isEmpty())
        return;
    painter.save();
    painter.setRenderHint(QPainter::Antialiasing);
    painter.setPen(QPen(ink, 2.9, Qt::SolidLine, Qt::RoundCap));
    painter.drawPoints(dots.constData(), int(dots.size()));
    painter.strokePath(arrows, QPen(ink, 1));
    painter.restore();
}
