#pragma once
#include <QCache>
#include <QTextLayout>
#include <memory>
#include <vector>

// Un caché por vista y por fuente. Solo guarda segmentos sin formatos.
using SegmentCache = QCache<QString, std::shared_ptr<const QTextLayout>>;

class LineLayout {
public:
    using Formats = QList<QTextLayout::FormatRange>;
    LineLayout(QString text, const QFont &font, QPaintDevice *device, int tabWidth,
               const Formats &formats, SegmentCache &cache);
    const QString &text() const { return source; }
    // El alcance horizontal crece a medida que se miden segmentos completos.
    qreal width() const { return advance; }
    bool complete() const { return ends.empty(); }
    void reuseWidths(const LineLayout &previous);
    void extend();
    void cover(qreal right);
    qreal cursorToX(int column);
    int xToCursor(qreal x, QTextLine::CursorPosition mode = QTextLine::CursorBetweenCharacters);
    bool measuredThrough(int column) const { return column <= measured; }
    QPair<int, int> characterEdges(int column);
    int nextCursorPosition(int column);
    std::unique_ptr<LineLayout> replacing(int start, int end, const QString &text, int tabWidth) const;
    void draw(QPainter *painter, QPointF origin, const Formats &selection);
    void drawCursor(QPainter *painter, QPointF origin, int column, int width);

private:
    struct Segment {
        int start;
        int end;
        qreal x;
    };
    const Segment &at(int column);
    using Layout = std::shared_ptr<const QTextLayout>;
    Layout cached(int start, int end) const;
    Layout resolve(const Segment &segment) const;
    qreal segmentWidth(int start, int end) const;
    void append(qreal width);
    QString source;
    std::vector<int> ends;
    QFont font;
    QPaintDevice *device;
    SegmentCache &cache;
    // El primero también cubre las filas sin cortes, con formatos o tabulaciones.
    Layout first;
    std::vector<Segment> segments;
    int measured = 0;
    qreal advance = 0;
};
