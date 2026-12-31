#include "line_layout.h"
#include "editor_font.h"
#include "vertical_grid.h"
#include <QApplication>
#include <QFontDatabase>
#include <QImage>
#include <QPainter>
#include <algorithm>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

static int checkSelectionMarks() {
    QImage canvas(280, 32, QImage::Format_ARGB32_Premultiplied);
    const auto font = editorFont();
    SegmentCache cache(65536);
    const auto render = [&](LineLayout &layout, int start, int count, QColor ink, qreal scroll = 0) {
        canvas.fill(Qt::white);
        QTextCharFormat format;
        format.setBackground(Qt::blue);
        QPainter painter(&canvas);
        painter.setFont(font);
        painter.setClipRect(canvas.rect());
        layout.draw(&painter, QPointF(-scroll, 0), {{start, count, format}}, ink, 28);
        painter.end();
        return canvas.copy();
    };
    const auto text = QStringLiteral("a b  c\t日 e\u0301");
    LineLayout row(text, font, &canvas, 128, {}, cache);
    const auto width = row.width();
    CHECK(render(row, 0, 0, Qt::red) == render(row, 0, 0, {}));
    CHECK(render(row, 0, 1, Qt::red) == render(row, 0, 1, {}));
    for (int i : {1, 3, 4, 6, 8}) {
        const auto base = render(row, i, 1, {});
        const auto marked = render(row, i, 1, Qt::red);
        const auto [left, right] = row.characterEdges(i);
        const QRect cell(left, 0, right - left, canvas.height());
        CHECK(marked.copy(cell) != base.copy(cell));
        CHECK(marked.pixelColor((left + right) / 2, 27) == Qt::blue);
        CHECK(marked.pixelColor((left + right) / 2, 28) == Qt::white);
        CHECK(marked.copy(0, 0, left, canvas.height()) == base.copy(0, 0, left, canvas.height()));
        CHECK(marked.copy(right, 0, canvas.width() - right, canvas.height()) ==
              base.copy(right, 0, canvas.width() - right, canvas.height()));
    }
    CHECK(row.width() == width && row.text() == text);
    LineLayout mixed(QStringLiteral("a אבג   ה ד"), font, &canvas, 32, {}, cache);
    const auto [left, right] = mixed.characterEdges(6);
    const QRect cell(left, 0, right - left, canvas.height());
    CHECK(render(mixed, 6, 1, Qt::red).copy(cell) != render(mixed, 6, 1, {}).copy(cell));
    LineLayout combined(QStringLiteral("a \u0301b"), font, &canvas, 32, {}, cache);
    CHECK(render(combined, 1, 2, Qt::red) == render(combined, 1, 2, {}));

    // Desplazamiento a caballo de dos segmentos. La selección llega al
    // final pero el índice de columnas solo debe cubrir la zona visible.
    const QString blanks(65536, ' ');
    LineLayout longRow(blanks, font, &canvas, 32, {}, cache);
    LineLayout shortRow(blanks.left(768), font, &canvas, 32, {}, cache);
    const auto scroll = shortRow.cursorToX(504);
    CHECK(render(longRow, 0, int(blanks.size()), Qt::red, scroll) ==
          render(shortRow, 0, 768, Qt::red, scroll));
    CHECK(!longRow.complete());
    for (int i : {511, 512, 513}) {
        CHECK(longRow.cursorToX(i) == shortRow.cursorToX(i));
        CHECK(longRow.xToCursor(shortRow.cursorToX(i)) == i);
    }
    return 0;
}

static int checkShortRows() {
    QImage canvas(720, 48, QImage::Format_ARGB32_Premultiplied);
    const auto font = editorFont();
    const auto text = QStringLiteral("café e\u0301 東京 🌍 אבג");
    SegmentCache cache(1024);
    LineLayout first(text, font, &canvas, 32, {}, cache);
    const auto *entry = cache.object({text, 0});
    CHECK(entry && cache.size() == 1);
    std::weak_ptr<const QTextLayout> saved = *entry;
    {
        const auto owners = saved.use_count();
        LineLayout second(text, font, &canvas, 64, {}, cache);
        CHECK(saved.use_count() == owners + 1 && second.width() == first.width());
        QTextCharFormat format;
        format.setForeground(Qt::red);
        LineLayout styled(text, font, &canvas, 64, {{0, 3, format}}, cache);
        CHECK(saved.use_count() == owners + 1 && cache.size() == 1);
        const auto draw = [&](LineLayout &row) {
            canvas.fill(Qt::white);
            QPainter painter(&canvas);
            painter.setFont(font);
            row.draw(&painter, QPointF(), {});
            painter.end();
            return canvas.copy();
        };
        CHECK(draw(second) == draw(first) && draw(styled) != draw(first));
    }
    const auto tab = QStringLiteral("\t東京");
    LineLayout narrow(tab, font, &canvas, 32, {}, cache);
    LineLayout wide(tab, font, &canvas, 64, {}, cache);
    CHECK(narrow.width() < wide.width());
    CHECK(cache.size() == 2 && !cache.contains({text, 0}));
    CHECK(cache.contains({tab, 32}) && cache.contains({tab, 64}));
    cache.clear();
    CHECK(first.cursorToX(1) > 0 && !saved.expired());
    return 0;
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    CHECK(checkSelectionMarks() == 0);
    CHECK(checkShortRows() == 0);
    const VerticalGrid grid(200, 19);
    CHECK(grid.maximum() == 199 * 19 && grid.singleStep() == 19);
    const int jump = grid.reveal(0, 149, 149, 677, true);
    CHECK(grid.first(jump) == 131 && grid.clipped(jump) == 3);
    CHECK(grid.reveal(jump, 149, 149, 677, false) == jump);
    CHECK(grid.reveal(jump, 131, 131, 677, false) < jump);
    CHECK(grid.position(199, 1) == grid.maximum());
    CHECK(grid.reveal(0, 199, 199, 10, false) == grid.maximum());
    const int limit = std::numeric_limits<int>::max();
    const VerticalGrid huge(limit, 19);
    CHECK(huge.first(huge.maximum()) == limit - 1);
    CHECK(huge.pageStep(677) == 35 && huge.singleStep() == 1);
    CHECK(huge.position(limit - 1, 18) == huge.maximum());
    CHECK(huge.reveal(0, limit - 1, limit - 1, 677, true) == limit - 19);
    CHECK(huge.reveal(huge.maximum(), 0, limit - 1, 677, false) == 0);
    QImage canvas(680, 40, QImage::Format_ARGB32_Premultiplied);
    auto font = QFontDatabase::systemFont(QFontDatabase::FixedFont);
    font.setPixelSize(14);
    const auto text = QStringLiteral("café é 東京 🌍 ").repeated(270);
    SegmentCache cache(1024);
    LineLayout row(text, font, &canvas, 32, {}, cache);
    CHECK(!cache.isEmpty() && cache.totalCost() <= cache.maxCost());
    cache.clear();
    // Una fila visible puede sobrevivir a la expulsión de todos sus segmentos.
    QTextLayout reference(text, font, &canvas);
    QTextOption option;
    option.setWrapMode(QTextOption::NoWrap);
    option.setTabStopDistance(32);
    reference.setTextOption(option);
    reference.setCacheEnabled(true);
    reference.beginLayout();
    auto line = reference.createLine();
    CHECK(line.isValid());
    line.setLineWidth(1e7);
    reference.endLayout();
    CHECK(!row.complete() && row.width() < line.horizontalAdvance());
    CHECK(row.xToCursor(0) == 0 && !row.complete());
    const auto before = row.width();
    row.extend();
    CHECK(row.width() > before && !row.complete());
    CHECK(row.cursorToX(int(text.size())) == line.cursorToX(int(text.size())));
    CHECK(row.complete() && row.width() == line.horizontalAdvance());
    cache.clear();
    for (int i = 0; i < text.size(); i = reference.nextCursorPosition(i)) {
        CHECK(row.cursorToX(i) == line.cursorToX(i));
        CHECK(row.nextCursorPosition(i) == reference.nextCursorPosition(i));
        const auto x = row.cursorToX(i);
        CHECK(row.xToCursor(x) == line.xToCursor(x));
    }
    CHECK(row.cursorToX(int(text.size())) == line.cursorToX(int(text.size())));
    QTextCharFormat format;
    format.setBackground(Qt::blue);
    const auto paintSelection = [&](auto &layout, qreal left, int start, int length, int cursor) {
        canvas.fill(Qt::white);
        QPainter painter(&canvas);
        painter.setFont(font);
        painter.setClipRect(canvas.rect());
        const QPointF origin(left, 0);
        layout.draw(&painter, origin, {{start, length, format}});
        layout.drawCursor(&painter, origin, cursor, 2);
        painter.end();
        return canvas.copy();
    };
    const auto render = [&](auto &layout) {
        const int anchor = int(text.size()) - 520;
        return paintSelection(layout, 145 - row.cursorToX(anchor), anchor - 22, 80, anchor + 18);
    };
    CHECK(render(row) == render(reference));
    // Una fila todavía visible no debe retener la composición de todas las columnas.
    SegmentCache bounded(65536);
    LineLayout longRow("START " + text + "END", font, &canvas, 32, {}, bounded);
    while (!longRow.complete())
        longRow.extend();
    const auto fullWidth = longRow.width();
    std::weak_ptr<const QTextLayout> last;
    for (const auto &key : bounded.keys()) {
        if (key.first.endsWith("END"))
            last = *bounded.object(key);
    }
    CHECK(!last.expired());
    bounded.clear();
    CHECK(last.expired() && longRow.width() == fullWidth);
    QPainter cropped(&canvas);
    cropped.setFont(font);
    cropped.setClipRect(canvas.rect());
    longRow.draw(&cropped, QPointF(), {});
    longRow.draw(&cropped, QPointF(-fullWidth - 2000, 0), {});
    CHECK(bounded.isEmpty());
    longRow.draw(&cropped, QPointF(canvas.width() - fullWidth, 0), {});
    cropped.end();
    CHECK(bounded.size() == 1 && bounded.keys().front().first.endsWith("END"));
    bounded.clear();
    CHECK(longRow.xToCursor(fullWidth) == longRow.text().size());
    CHECK(longRow.cursorToX(int(longRow.text().size())) == fullWidth);
    bounded.clear();
    const auto edges = longRow.characterEdges(int(longRow.text().size()) - 1);
    CHECK(edges.second == qRound(fullWidth) && edges.first < edges.second);
    cache.clear();
    CHECK(render(row) == render(reference));
    LineLayout partial(text, font, &canvas, 32, {}, cache);
    CHECK(render(partial) == render(reference));
    CHECK(partial.xToCursor(row.width()) == int(text.size()));
    cache.clear();

    // Un tramo Unicode repetido entre identificadores distintos se compone
    // una sola vez mientras permanezca en la caché de la vista.
    const auto phrase = QStringLiteral("é 東京 🌍 ");
    QString varied;
    for (int i = 0; i < 200; ++i)
        varied += QString::number(100000 + i) + " café " + phrase;
    // La fuente que Qt llama FixedFont puede ser proporcional en Wine.
    const auto general = QFontDatabase::systemFont(QFontDatabase::GeneralFont);
    for (const auto &candidate : {font, general}) {
        if (!QFontInfo(candidate).fixedPitch()) {
            SegmentCache fallback(65536);
            LineLayout proportional(varied, candidate, &canvas, 32, {}, fallback);
            while (!proportional.complete())
                proportional.extend();
            CHECK(!fallback.isEmpty() && !fallback.contains({phrase, 0}));
        }
    }
    bounded.clear();
    // La referencia y la fila deben usar la misma cadena de fuentes del editor.
    const auto production = editorFont();
    LineLayout variedRow(varied, production, &canvas, 32, {}, bounded);
    // La primera composición debe dejar las columnas lejanas para después.
    CHECK(bounded.size() == 1);
    const int firstCut = int(bounded.keys().front().first.size());
    CHECK(firstCut >= 96 && firstCut <= 160);
    CHECK(varied.at(firstCut - 1) == ' ' && varied.at(firstCut).isLetterOrNumber());
    CHECK(variedRow.measuredThrough(firstCut) && !variedRow.measuredThrough(firstCut + 1));
    // Una marca después de un espacio puede pertenecer al mismo grafema.
    // Tampoco separar una palabra larga ni alterar una tabla con tabulaciones.
    for (const auto &prefix : {QString(170, 'x'), QString(126, 'x') + QStringLiteral(" \u0301") + QString(45, 'y'),
                               QStringLiteral("\t")}) {
        SegmentCache isolated(65536);
        LineLayout unsplit(prefix + varied, production, &canvas, 32, {}, isolated);
        CHECK(!unsplit.complete() && unsplit.measuredThrough(161));
    }
    QTextLayout whole(varied, production, &canvas);
    whole.setTextOption(option);
    whole.setCacheEnabled(true);
    whole.beginLayout();
    auto wholeLine = whole.createLine();
    CHECK(wholeLine.isValid());
    wholeLine.setLineWidth(1e7);
    whole.endLayout();
    while (!variedRow.complete())
        variedRow.extend();
    CHECK(bounded.contains({phrase, 0}) == QFontInfo(production).fixedPitch());
    CHECK(bounded.totalCost() >= 128 * bounded.size());
    CHECK(variedRow.width() == wholeLine.horizontalAdvance());
    bounded.clear();
    for (int i = 0; i < varied.size(); i = whole.nextCursorPosition(i)) {
        CHECK(variedRow.cursorToX(i) == wholeLine.cursorToX(i));
        CHECK(variedRow.nextCursorPosition(i) == whole.nextCursorPosition(i));
        const auto x = wholeLine.cursorToX(i);
        CHECK(variedRow.xToCursor(x) == wholeLine.xToCursor(x));
    }
    const auto across = 200 - wholeLine.cursorToX(firstCut);
    CHECK(paintSelection(variedRow, across, firstCut - 12, 32, firstCut) ==
          paintSelection(whole, across, firstCut - 12, 32, firstCut));
    const int center = int(varied.size() / 2);
    const auto left = 190 - wholeLine.cursorToX(center);
    CHECK(paintSelection(variedRow, left, center - 12, 38, center) ==
          paintSelection(whole, left, center - 12, 38, center));

    // Compartir la caché al cambiar la sangría nunca debe fijar el ancho anterior.
    SegmentCache tabCache(65536);
    const auto indented = QStringLiteral("\tID\t") + varied;
    const auto fields = QStringLiteral("café é 東京 🌍\t\t").repeated(200) + "END\t";
    const auto checkTabs = [&](const QString &value, int distance, int cut) {
        LineLayout table(value, production, &canvas, distance, {}, tabCache);
        CHECK(!table.complete());
        QTextLayout referenceTabs(value, production, &canvas);
        auto stops = option;
        stops.setTabStopDistance(distance);
        referenceTabs.setTextOption(stops);
        referenceTabs.setCacheEnabled(true);
        referenceTabs.beginLayout();
        auto tabLine = referenceTabs.createLine();
        CHECK(tabLine.isValid());
        tabLine.setLineWidth(1e7);
        referenceTabs.endLayout();
        for (int i = 0; i < value.size(); i = referenceTabs.nextCursorPosition(i)) {
            const auto x = tabLine.cursorToX(i);
            CHECK(table.cursorToX(i) == x);
            CHECK(table.nextCursorPosition(i) == referenceTabs.nextCursorPosition(i));
            CHECK(table.xToCursor(x) == tabLine.xToCursor(x));
        }
        CHECK(table.width() == tabLine.horizontalAdvance());
        const auto x = tabLine.cursorToX(cut);
        for (int dx = -distance; dx <= distance; ++dx) {
            for (auto mode : {QTextLine::CursorBetweenCharacters, QTextLine::CursorOnCharacter})
                CHECK(table.xToCursor(x + dx, mode) == tabLine.xToCursor(x + dx, mode));
        }
        const int from = std::max(0, cut - 12);
        CHECK(paintSelection(table, 240 - x, from, 40, cut) ==
              paintSelection(referenceTabs, 240 - x, from, 40, cut));
        return 0;
    };
    const int cut = int(fields.lastIndexOf('\t', fields.size() - 513)) + 1;
    for (int distance : {16, 32, 35, 64}) {
        CHECK(checkTabs(indented, distance, 4) == 0);
        CHECK(checkTabs(fields, distance, cut) == 0);
    }
    for (const int column : {255, 256}) {
        LineLayout edge(QString(column, 'a') + "\t" + varied, production, &canvas, 32, {}, tabCache);
        CHECK(!edge.complete());
    }
    LineLayout original(fields, production, &canvas, 32, {}, tabCache);
    while (!original.complete())
        original.extend();
    LineLayout resized(fields, production, &canvas, 64, {}, tabCache);
    resized.reuseWidths(original);
    CHECK(!resized.complete());
    LineLayout shifted("prefix added before the first field " + fields, production, &canvas,
                       32, {}, tabCache);
    tabCache.clear();
    shifted.reuseWidths(original);
    CHECK(shifted.complete() && tabCache.isEmpty());
    LineLayout recalculated(shifted.text(), production, &canvas, 32, {}, tabCache);
    while (!recalculated.complete())
        recalculated.extend();
    CHECK(shifted.width() == recalculated.width() && shifted.width() > original.width());
    CHECK(shifted.cursorToX(cut) == recalculated.cursorToX(cut));
    CHECK(shifted.xToCursor(shifted.width()) == shifted.text().size());

    // Reutilizar medidas sin depender de que queden glifos en la caché.
    const auto inserted = "x" + varied;
    LineLayout reused(inserted, production, &canvas, 32, {}, bounded);
    CHECK(!reused.complete());
    bounded.clear();
    reused.reuseWidths(variedRow);
    CHECK(reused.complete() && bounded.isEmpty());
    LineLayout fresh(inserted, production, &canvas, 32, {}, bounded);
    while (!fresh.complete())
        fresh.extend();
    CHECK(reused.width() == fresh.width());
    CHECK(reused.cursorToX(center) == fresh.cursorToX(center));
    CHECK(reused.xToCursor(-left) == fresh.xToCursor(-left));
    CHECK(paintSelection(reused, left, center - 12, 38, center) ==
          paintSelection(fresh, left, center - 12, 38, center));

    LineLayout partialRow(varied, production, &canvas, 32, {}, bounded);
    partialRow.extend();
    LineLayout limited(inserted, production, &canvas, 32, {}, bounded);
    const auto initialWidth = limited.width();
    limited.reuseWidths(partialRow);
    CHECK(!limited.complete() && limited.width() > initialWidth);
    limited.extend();
    CHECK(limited.width() < fresh.width());

    // Un cambio del mismo largo en el último fragmento exige volver a medirlo.
    auto changed = inserted;
    changed.replace("100199", "10東199");
    LineLayout edited(changed, production, &canvas, 32, {}, bounded);
    edited.reuseWidths(variedRow);
    CHECK(!edited.complete() && edited.width() > initialWidth);
    edited.extend();
    LineLayout rebuilt(changed, production, &canvas, 32, {}, bounded);
    while (!rebuilt.complete())
        rebuilt.extend();
    CHECK(edited.complete() && edited.width() == rebuilt.width());
    SegmentCache otherCache(65536);
    LineLayout isolated(inserted, production, &canvas, 32, {}, otherCache);
    isolated.reuseWidths(variedRow);
    CHECK(isolated.width() == initialWidth);

    for (const auto &suffix : {QStringLiteral("\t"), QStringLiteral("עברית"),
                               QStringLiteral("\u2066x\u2069"), QStringLiteral("👩🏽‍💻")}) {
        LineLayout mixed(text + suffix, font, &canvas, 32, {}, cache);
        CHECK(mixed.complete() && cache.isEmpty() && mixed.width() > 0);
    }
    LineLayout styled(text, font, &canvas, 32, {{0, 500, format}}, cache);
    CHECK(cache.isEmpty() && styled.width() > 0);
    const auto preview = row.replacing(0, 3, "日", 32);
    CHECK(preview->text() == "日" + text.mid(3) && row.text() == text);
    CHECK(!preview->complete());

    const QString code = "abcdef";
    LineLayout token(code, font, &canvas, 32, {{0, 6, format}}, cache);
    const auto composed = token.replacing(1, 4, "字", 32);
    LineLayout expected("a字ef", font, &canvas, 32, {{0, 1, format}, {2, 2, format}}, cache);
    const auto painted = [&](LineLayout &layout) {
        canvas.fill(Qt::white);
        QPainter painter(&canvas);
        layout.draw(&painter, QPointF(), {});
        painter.end();
        return canvas.copy();
    };
    CHECK(painted(*composed) == painted(expected));
    CHECK(token.text() == code);
    return 0;
}
