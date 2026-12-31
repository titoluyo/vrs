// Dibujo de una ventana de 960 px a mitad de una fila ya compuesta.
#include "line_layout.h"
#include "editor_font.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QImage>
#include <QPainter>
#include <cstdio>

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QImage canvas(960, 19, QImage::Format_RGB32);
    const auto font = editorFont();
    QPainter painter(&canvas);
    painter.setFont(font);
    painter.setClipRect(canvas.rect());
    QTextCharFormat format;
    format.setBackground(QColor("#264f78"));
    struct Pattern { const char *name; QString text; };
    const Pattern patterns[] = {{"blanks", " "}, {"ascii", "a b  c   d "},
                                {"tabs", "abc\tx\tZ "}, {"unicode", "café é   🌍 "}};
    for (const auto &pattern : patterns) {
        SegmentCache cache(65536);
        const auto text = pattern.text.repeated(1000000 / pattern.text.size());
        LineLayout line(text, font, &canvas, 32, {}, cache);
        const QPointF at(-qRound(line.cursorToX(int(text.size() / 2))), 0);
        const LineLayout::Formats selection{{0, int(text.size()), format}};
        for (int i = -3; i < 21; ++i) {
            QElapsedTimer timer;
            timer.start();
#ifdef BEFORE
            line.draw(&painter, at, selection);
#else
            line.draw(&painter, at, selection, QColor(204, 204, 204, 45), 19);
#endif
            const auto ns = timer.nsecsElapsed();
            if (i >= 0)
                std::printf("%s,%d,%d,%lld\n", pattern.name, int(text.size()), i,
                            static_cast<long long>(ns));
        }
    }
}
