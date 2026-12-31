// Consultas directas al adaptador de accesibilidad, sin transporte AT-SPI.
#include "editor.h"
#include "window.h"
#include <QAccessible>
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTemporaryDir>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
int measure(int bytes, bool wide) {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    QFile file(dir.filePath("lectura.txt"));
    const QString sample = QStringLiteral("café é 東京 👩🏽‍💻 🌍 אבג ");
    const auto row = sample.repeated(wide ? 1024 : 1) + QStringLiteral("\r\n");
    const auto data = row.toUtf8();
    const int repeats = bytes / int(data.size());
    const int length = repeats * int(row.size());
    const int at = length - 2 - int(sample.size());
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(data.repeated(repeats)) == repeats * data.size());
    file.close();

    Window window;
    CHECK(window.openFile(file.fileName()));
    window.show();
    auto *editor = window.editorAt(0);
    auto *iface = QAccessible::queryAccessibleInterface(editor);
    CHECK(iface && iface->textInterface());
    auto *text = iface->textInterface();
    const auto initial = window.progress();
    QElapsedTimer timer;
    timer.start();
    CHECK(text->characterCount() == length);
    const auto cold = timer.nsecsElapsed();
    CHECK(window.progress().indexed == initial.indexed);
    CHECK(text->text(at, length - 2) == sample);
    CHECK(window.progress().indexed == initial.indexed);
    text->setSelection(0, at, length);
    QApplication::processEvents();
    const auto complete = window.progress();
    CHECK(complete.indexed == complete.bytes && initial.revision == complete.revision);
    QJsonArray sizes, fragments, selections, positions, lines;
    for (int i = 0; i < 32; ++i) {
        timer.start();
        const auto count = text->characterCount();
        sizes.append(timer.nsecsElapsed());
        CHECK(count == length);
        const auto start = at - i * (wide ? int(sample.size()) : int(row.size()));
        timer.start();
        const auto phrase = text->text(start, start + int(sample.size()));
        fragments.append(timer.nsecsElapsed());
        CHECK(phrase == sample);
        int begin = -1, end = -1;
        timer.start();
        const auto line = text->textAtOffset(start, QAccessible::LineBoundary, &begin, &end);
        lines.append(timer.nsecsElapsed());
        CHECK(line == row && begin == start - start % int(row.size()) && end == begin + row.size());
        int a = -1, b = -1;
        timer.start();
        text->selection(0, &a, &b);
        selections.append(timer.nsecsElapsed());
        CHECK(a == at && b == length);
        timer.start();
        const auto cursor = editor->inputMethodQuery(Qt::ImAbsolutePosition);
        positions.append(timer.nsecsElapsed());
        CHECK(cursor.isValid() && cursor.toInt() == length);
    }
    QJsonArray characters, beforeChars, afterChars;
    if (QCoreApplication::arguments().contains("--characters")) {
        // Consultar desde el interior de un grafema con modificador y ZWJ.
        const QString cluster = QStringLiteral("👩🏽‍💻");
        const int offset = int(sample.indexOf(cluster));
        CHECK(offset > 0);
        for (int i = 0; i < 32; ++i) {
            const int start = at - i * (wide ? int(sample.size()) : int(row.size())) + offset;
            const int finish = start + int(cluster.size());
            int begin = -1, end = -1;
            timer.start();
            const auto current = text->textAtOffset(start + 1, QAccessible::CharBoundary, &begin, &end);
            characters.append(timer.nsecsElapsed());
            CHECK(current == cluster && begin == start && end == finish);
            timer.start();
            const auto before = text->textBeforeOffset(finish, QAccessible::CharBoundary, &begin, &end);
            beforeChars.append(timer.nsecsElapsed());
            CHECK(before == cluster && begin == start && end == finish);
            timer.start();
            const auto after = text->textAfterOffset(start - 1, QAccessible::CharBoundary, &begin, &end);
            afterChars.append(timer.nsecsElapsed());
            CHECK(after == cluster && begin == start && end == finish);
        }
    }
    QJsonArray words, beforeWords, afterWords;
    if (QCoreApplication::arguments().contains("--words")) {
        const QString word = QStringLiteral("café");
        for (int i = 0; i < 32; ++i) {
            const int start = at - i * (wide ? int(sample.size()) : int(row.size()));
            const int finish = start + int(word.size());
            int begin = -1, end = -1;
            timer.start();
            const auto current = text->textAtOffset(start + 2, QAccessible::WordBoundary, &begin, &end);
            words.append(timer.nsecsElapsed());
            CHECK(current == word && begin == start && end == finish);
            timer.start();
            const auto before = text->textBeforeOffset(finish, QAccessible::WordBoundary, &begin, &end);
            beforeWords.append(timer.nsecsElapsed());
            CHECK(before == word && begin == start && end == finish);
            timer.start();
            const auto after = text->textAfterOffset(start - 1, QAccessible::WordBoundary, &begin, &end);
            afterWords.append(timer.nsecsElapsed());
            CHECK(after == word && begin == start && end == finish);
        }
    }
    QJsonArray paragraphs, beforeParagraphs, afterParagraphs;
    QJsonArray previous, next;
    const auto neighbors = [&](QAccessible::TextBoundaryType type, QJsonArray &beforeTimes,
                               QJsonArray &afterTimes) {
        const int width = int(row.size());
        for (int i = 0; i < 32; ++i) {
            const int start = at - i * (wide ? int(sample.size()) : width);
            const int current = start - start % width;
            CHECK(current >= width);
            int begin = -1, end = -1;
            timer.start();
            if (type == QAccessible::ParagraphBoundary) {
                const auto paragraph = text->textAtOffset(start, type, &begin, &end);
                paragraphs.append(timer.nsecsElapsed());
                CHECK(paragraph == row && begin == current && end == current + width);
                timer.start();
            }
            const auto before = text->textBeforeOffset(start, type, &begin, &end);
            beforeTimes.append(timer.nsecsElapsed());
            CHECK(before == row && begin == current - width && end == current);
            timer.start();
            const auto after = text->textAfterOffset(start - width, type, &begin, &end);
            afterTimes.append(timer.nsecsElapsed());
            CHECK(after == row && begin == current && end == current + width);
        }
        return 0;
    };
    if (QCoreApplication::arguments().contains("--adjacent"))
        CHECK(neighbors(QAccessible::LineBoundary, previous, next) == 0);
    if (QCoreApplication::arguments().contains("--paragraphs"))
        CHECK(neighbors(QAccessible::ParagraphBoundary, beforeParagraphs, afterParagraphs) == 0);
    CHECK(window.progress().revision == initial.revision && window.close());
    QJsonObject result{{"bytes", qint64(initial.bytes)}, {"wide", wide}, {"units", length},
        {"indexed", qint64(initial.indexed)}, {"firstCountNs", cold}, {"countNs", sizes},
        {"lineNs", lines}, {"rangeNs", fragments}, {"selectionNs", selections}, {"imeNs", positions}};
    if (!characters.isEmpty()) {
        result.insert("characterNs", characters);
        result.insert("beforeCharNs", beforeChars);
        result.insert("afterCharNs", afterChars);
    }
    if (!words.isEmpty()) {
        result.insert("wordNs", words);
        result.insert("beforeWordNs", beforeWords);
        result.insert("afterWordNs", afterWords);
    }
    if (!paragraphs.isEmpty()) {
        result.insert("paragraphNs", paragraphs);
        result.insert("beforeParagraphNs", beforeParagraphs);
        result.insert("afterParagraphNs", afterParagraphs);
    }
    if (!previous.isEmpty()) {
        result.insert("previousNs", previous);
        result.insert("nextNs", next);
    }
    std::puts(QJsonDocument(result).toJson(QJsonDocument::Compact).constData());
    std::fflush(stdout);
    return 0;
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    for (int size : {100 * 1024, 1024 * 1024, 10 * 1024 * 1024})
        for (bool wide : {false, true})
            CHECK(measure(size, wide) == 0);
    return 0;
}
