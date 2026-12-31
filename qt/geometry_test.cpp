#include "editor.h"
#include "window.h"
#include <QAccessible>
#include <QApplication>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QFile>
#include <QScreen>
#include <QTimer>
#include <QWindow>
#include <QInputMethodEvent>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMouseEvent>
#include <QPointer>
#include <QScrollBar>
#include <QTemporaryDir>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
void click(Editor *editor, const QPoint &point, Qt::KeyboardModifiers mods = {}) {
    auto *area = editor->viewport();
    const auto local = area->mapFromGlobal(point);
    for (auto type : {QEvent::MouseButtonPress, QEvent::MouseButtonRelease}) {
        QMouseEvent event(type, local, point, Qt::LeftButton,
                          type == QEvent::MouseButtonPress ? Qt::LeftButton : Qt::NoButton, mods);
        QApplication::sendEvent(area, &event);
    }
    QApplication::processEvents();
}

// Wayland puede anunciar el factor de escala después de mostrar la ventana.
// Para el recorrido manual se desconoce la escala de llegada.
enum class Move { Start, Away, Back, Named };

bool settled(Window &window, const QPointer<QScreen> &origin, Move step, const QString &target = {}) {
    const auto name = target.section('=', 0, 0);
    const qreal expected = target.section('=', 1).toDouble();
    const bool named = step == Move::Named;
    QEventLoop loop;
    QTimer poll;
    QElapsedTimer stable;
    QPointer<QScreen> candidate;
    QRect bounds;
    qreal scale = 0;
    bool ready = false;
    auto *handle = window.windowHandle();
    QObject::connect(&poll, &QTimer::timeout, &loop, [&] {
        if (!window.isVisible() || (!named && step != Move::Start && !origin)) {
            loop.quit();
            return;
        }
        auto *screen = handle->screen();
        if (!handle->isExposed() || !screen
            || (named && (screen->name() != name || !qFuzzyCompare(window.devicePixelRatioF(), expected)))
            || (step == Move::Away && screen == origin)
            || (step == Move::Back && screen != origin)) {
            stable.invalidate();
            return;
        }
        if (!stable.isValid() || screen != candidate || bounds != handle->geometry()
            || !qFuzzyCompare(scale, handle->devicePixelRatio())) {
            candidate = screen;
            bounds = handle->geometry();
            scale = handle->devicePixelRatio();
            stable.start();
        } else if (stable.elapsed() >= (named ? 150 : 750)) {
            ready = true;
            loop.quit();
        }
    });
    poll.start(50);
    QTimer::singleShot(named ? 8000 : 60000, &loop, &QEventLoop::quit);
    loop.exec();
    if (!ready && named)
        qWarning("Destino %s, pantalla %s, escala %g", qPrintable(target),
                 handle->screen() ? qPrintable(handle->screen()->name()) : "-", window.devicePixelRatioF());
    return ready;
}

int measure(Window &window, const QString &content, int wideEnd, const QString &label = {}) {
    const QPointer<QScreen> initial = window.windowHandle()->screen();
    auto *editor = window.editorAt(0);
    auto *viewport = editor->viewport();
    auto *iface = QAccessible::queryAccessibleInterface(editor);
    CHECK(iface && iface->textInterface());
    auto *text = iface->textInterface();
    const auto logicalWidth = viewport->width();
    const auto captured = viewport->grab();
    CHECK(!captured.isNull());
    const qreal scale = viewport->devicePixelRatioF();
    CHECK(qFuzzyCompare(captured.devicePixelRatioF(), scale));
    CHECK(qAbs(captured.width() - viewport->width() * scale) <= 1);
    CHECK(qAbs(captured.height() - viewport->height() * scale) <= 1);
    const auto cursor = [editor] {
        return editor->inputMethodQuery(Qt::ImCursorRectangle).toRect();
    };
    const auto first = text->characterRect(0);
    CHECK(!first.isEmpty() && first.topLeft() == editor->mapToGlobal(cursor().topLeft()));
    const auto errors = [text](int at) {
        const auto box = text->characterRect(at);
        if (box.isEmpty())
            return 5;
        int count = 0;
        for (auto point : {box.topLeft(), box.topRight(), box.center(), box.bottomLeft(), box.bottomRight()}) {
            const int actual = text->offsetAtPoint(point);
            if (actual != at) {
                std::fprintf(stderr, "(%d, %d): %d en vez de %d\n", point.x(), point.y(), actual, at);
                ++count;
            }
        }
        return count;
    };
    int misses = 0;
    for (int at : {0, 1, 2, 3, 4, 6, 9, 10, 11, 12, 15, 16, 17})
        misses += errors(at);
    click(editor, first.bottomLeft());
    const bool hitFirst = text->cursorPosition() == 0;
    click(editor, first.topLeft());
    click(editor, text->characterRect(6).topLeft(), Qt::ShiftModifier);
    int start = -1, end = -1;
    text->selection(0, &start, &end);
    CHECK(start == 0 && end == 6 && text->text(0, 6) == content.left(6));
    text->setCursorPosition(15);
    const auto rtl = text->characterRect(15);
    const bool leading = editor->mapToGlobal(cursor().topLeft()).x() == rtl.right() + 1;
    text->setCursorPosition(9);
    const auto before = cursor();
    QInputMethodEvent preedit("仮名", {{QInputMethodEvent::Cursor, 1, 1, {}}});
    QApplication::sendEvent(editor, &preedit);
    CHECK(cursor().x() == before.x() + editor->fontMetrics().horizontalAdvance("仮"));
    QInputMethodEvent cancel;
    QApplication::sendEvent(editor, &cancel);
    CHECK(cursor() == before);
    text->setCursorPosition(wideEnd);
    QApplication::processEvents();
    const auto visible = [&] {
        const auto rect = cursor();
        return !rect.isEmpty() && viewport->rect().contains(viewport->mapFrom(editor, rect.topLeft()));
    };
    CHECK(visible() && editor->horizontalScrollBar()->value() > 0);
    // El IME usa el rectángulo provisional para situar su lista de candidatos.
    const auto savedCursor = cursor();
    const auto savedLeft = editor->horizontalScrollBar()->value();
    const auto savedRevision = window.progress().revision;
    QInputMethodEvent atEnd(QStringLiteral("東京仮名"), {});
    QApplication::sendEvent(editor, &atEnd);
    QApplication::processEvents();
    const auto shifted = cursor();
    const int advance = editor->horizontalScrollBar()->value() - savedLeft;
    CHECK(editor->scrollPosition().left == savedLeft);
    CHECK(visible() && advance > 0);
    CHECK(text->cursorPosition() == wideEnd && window.progress().revision == savedRevision);
    QInputMethodEvent atStart(QStringLiteral("東京仮名"), {{QInputMethodEvent::Cursor, 0, 1, {}}});
    QApplication::sendEvent(editor, &atStart);
    CHECK(visible() && cursor().x() == savedCursor.x());
    QApplication::sendEvent(editor, &atEnd);
    CHECK(visible());
    QApplication::sendEvent(editor, &cancel);
    CHECK(cursor() == savedCursor && editor->horizontalScrollBar()->value() == savedLeft);
    CHECK(text->text(0, -1) == content && window.progress().revision == savedRevision);
    auto font = editor->font();
    font.setPixelSize(20);
    editor->setFont(font);
    QApplication::processEvents();
    const bool fontVisible = visible();
    text->setCursorPosition(0);
    editor->restoreScroll({700, 0});
    CHECK(editor->horizontalScrollBar()->value() == 700);
    font.setPixelSize(14);
    editor->setFont(font);
    QApplication::processEvents();
    const bool manualScroll = editor->horizontalScrollBar()->value() == 700;
    editor->restoreScroll({0, 0});
    const int mixed = wideEnd + 2;
    int mixedErrors = 0;
    for (int at = mixed; at <= mixed + 8; ++at)
        mixedErrors += errors(at);
    // En esta línea el último grafema ocupa dos unidades UTF-16. Una
    // caja mínima de un píxel podría ocultar un avance nulo del glifo.
    const int emojiAdvance = text->characterRect(mixed + 10).x() - text->characterRect(mixed + 8).x();
    // Una solicitud de lectura no debe mover el cursor ni reemplazar la selección.
    text->setSelection(0, 0, 6);
    const auto revision = window.progress().revision;
    const auto inView = [viewport, text](int offset) {
        const auto box = text->characterRect(offset);
        return !box.isEmpty() && viewport->rect().contains(viewport->mapFromGlobal(box.center()))
               && text->offsetAtPoint(box.center()) == offset;
    };
    const int last = int(content.size()) - 1;
    CHECK(!inView(wideEnd - 1) && !inView(last));
    text->scrollToSubstring(wideEnd - 40, wideEnd);
    QApplication::processEvents();
    CHECK(inView(wideEnd - 40));
    // En pantallas pequeñas a escala alta, el intervalo puede superar la
    // página. En ese caso debe verse el inicio y luego el último tramo.
    const auto firstBox = text->characterRect(wideEnd - 40);
    const auto lastBox = text->characterRect(wideEnd - 1);
    CHECK(!firstBox.isEmpty() && !lastBox.isEmpty());
    const int span = lastBox.right() + 1 - firstBox.left();
    if (span >= editor->horizontalScrollBar()->pageStep()) {
        text->scrollToSubstring(wideEnd - 10, wideEnd);
        QApplication::processEvents();
        CHECK(inView(wideEnd - 10));
    }
    CHECK(inView(wideEnd - 1));
    const int scroll = editor->horizontalScrollBar()->value();
    CHECK(scroll > 0);
    text->scrollToSubstring(0, int(content.size()) + 1);
    text->scrollToSubstring(0, 5);  // Dentro del grafema e + acento.
    text->scrollToSubstring(6, 1);
    text->scrollToSubstring(-1, 1);
    CHECK(editor->horizontalScrollBar()->value() == scroll);
    text->scrollToSubstring(last - 21, last + 1);
    QApplication::processEvents();
    CHECK(inView(last - 21) && inView(last));
    CHECK(editor->verticalScrollBar()->value() > 0);
    text->scrollToSubstring(0, last + 1);
    QApplication::processEvents();
    CHECK(inView(0) && inView(4));
    text->selection(0, &start, &end);
    CHECK(start == 0 && end == 6 && text->cursorPosition() == 6);
    CHECK(revision == window.progress().revision);
    text->setCursorPosition(0);
    CHECK(text->text(0, -1) == content);
    // Primera fila parcialmente visible. Pintura, puntero y accesibilidad
    // deben compartir la misma frontera, incluso en una escala fraccionaria.
    editor->restoreScroll({0, 0, first.height() - 1});
    const auto partial = text->characterRect(0);
    CHECK(partial.bottom() == first.top());
    CHECK(text->offsetAtPoint(partial.bottomLeft()) == 0);
    CHECK(text->offsetAtPoint(partial.bottomLeft() + QPoint(0, 1)) == 9);
    editor->verticalScrollBar()->triggerAction(QAbstractSlider::SliderToMaximum);
    CHECK(inView(last) && !inView(last - 8));
    const auto below = viewport->mapToGlobal(QPoint(0, viewport->height() - 1));
    click(editor, below);
    CHECK(text->cursorPosition() == content.size());
    CHECK(revision == window.progress().revision);
    text->setCursorPosition(0);
    QJsonObject result{{"platform", QApplication::platformName()}, {"scale", scale},
        {"logicalWidth", logicalWidth}, {"imageWidth", captured.width()},
        {"offsetErrors", misses}, {"bottomClick", hitFirst}, {"rtlCaret", leading},
        {"preeditX", shifted.x()}, {"preeditScroll", advance}, {"restoredX", savedCursor.x()},
        {"visibleAfterFontChange", fontVisible}, {"manualScroll", manualScroll},
        {"emojiAdvance", emojiAdvance}, {"mixedErrors", mixedErrors}, {"scrollToSubstring", true}};
    if (!label.isEmpty()) {
        CHECK(initial && initial == window.windowHandle()->screen());
        CHECK(qFuzzyCompare(scale, viewport->devicePixelRatioF()));
        result.insert("screen", label);
    }
    std::puts(QJsonDocument(result).toJson(QJsonDocument::Compact).constData());
    std::fflush(stdout);
    CHECK(!misses && hitFirst && leading && fontVisible && manualScroll && !mixedErrors && emojiAdvance > 0);
    return 0;
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    QFile file(dir.filePath("escala.txt"));
    const auto wide = QStringLiteral("abc café 東京 ").repeated(500);
    const auto prefix = QStringLiteral("Aé\tBéZ\r\nHola\r\nאבג\r\n");
    const auto content = prefix + wide + QStringLiteral("\r\nabcאבג. 🌍") + QStringLiteral("\r\nabcdef").repeated(200);
    const int wideEnd = int(prefix.size() + wide.size());
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(content.toUtf8()) == content.toUtf8().size());
    file.close();
    Window window;
    CHECK(window.openFile(file.fileName()));
    window.show();
    app.processEvents();
    const auto targets = app.arguments().mid(1);
    if (targets.isEmpty()) {
        CHECK(measure(window, content, wideEnd) == 0);
    } else if (targets == QStringList{"--monitors"}) {
        CHECK(app.screens().size() >= 2);
        const QStringList platforms{"xcb", "wayland", "windows", "cocoa"};
        CHECK(platforms.contains(app.platformName()));
        QPointer<QScreen> origin;
        for (const auto step : {Move::Start, Move::Away, Move::Back}) {
            if (step == Move::Away)
                std::fprintf(stderr, "Mueve la ventana a otra pantalla.\n");
            if (step == Move::Back)
                std::fprintf(stderr, "Devuelve la ventana a la pantalla inicial.\n");
            CHECK(settled(window, origin, step));
            if (step == Move::Start)
                origin = window.windowHandle()->screen();
            CHECK(measure(window, content, wideEnd, step == Move::Away ? "B" : "A") == 0);
            CHECK(origin);
        }
    } else {
        for (const auto &target : targets) {
            CHECK(settled(window, {}, Move::Named, target));
            CHECK(measure(window, content, wideEnd, window.windowHandle()->screen()->name()) == 0);
        }
    }
    CHECK(window.close());
    CHECK(file.open(QIODevice::ReadOnly) && file.readAll() == content.toUtf8());
    return 0;
}
