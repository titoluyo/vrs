#include "editor.h"
#include "window.h"
#include <QAccessible>
#include <QApplication>
#include <QFile>
#include <QKeyEvent>
#include <QLineEdit>
#include <QScrollBar>
#include <QTemporaryDir>
#include <QtCore/qtestsupport_core.h>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
bool selection(Editor *editor, const QColor &background) {
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    if (!text || text->selectionCount() != 1)
        return false;
    int start = -1, end = -1;
    text->selection(0, &start, &end);
    if (start != 0 || end != 12)
        return false;
    auto *area = editor->viewport();
    auto rect = text->characterRect(start).united(text->characterRect(end - 1));
    rect.moveTopLeft(area->mapFromGlobal(rect.topLeft()));
    // Excluir el cursor y los márgenes, incluso en pantallas Retina.
    const auto pixels = area->grab(rect.adjusted(2, 2, -2, -2)).toImage();
    int fill = 0, bright = 0;
    for (int y = 0; y < pixels.height(); ++y) {
        for (int x = 0; x < pixels.width(); ++x) {
            const auto color = pixels.pixelColor(x, y);
            if (color == background)
                ++fill;
            if (qGray(color.rgb()) > 180)
                ++bright;
        }
    }
    return fill > pixels.width() && bright > 5;
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid() && app.arguments().size() == 2);
    QFile file(dir.filePath("contraste.txt"));
    const QByteArray content("Hola mundo!!\r\nOtra linea\r\n");
    CHECK(file.open(QIODevice::WriteOnly) && file.write(content) == content.size());
    file.close();
    Window window;
    CHECK(window.importExtension(app.arguments().at(1)));
    CHECK(window.openFile(file.fileName()));
    window.show();
    if (app.platformName() == "xcb")
        window.activateWindow();
    auto *editor = window.editorAt(0);
    // La ventana puede recordar el editor antes de recibir el foco del sistema.
    CHECK(QTest::qWaitFor([editor] { return editor->hasFocus(); }, 5000));
    app.processEvents();
    CHECK(editor->verticalScrollBar()->maximum() == 0);
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(text);
    const auto first = editor->viewport()->grab().toImage();
    const auto box = text->characterRect(0);
    const auto y = editor->viewport()->mapFromGlobal(box.center()).y();
    CHECK(first.pixelColor(first.width() / 2, qRound(y * first.devicePixelRatio())) == QColor("#e1f5ff"));
    text->setSelection(0, 0, 12);
    app.processEvents();
    CHECK(selection(editor, QColor("#001030")));
    window.command("workbench.view.extensions");
    app.processEvents();
    auto *filter = window.findChild<QLineEdit *>("extensions");
    CHECK(filter && filter->hasFocus() && editor->activeView());
    CHECK(selection(editor, QColor("#582154")));
    QKeyEvent back(QEvent::KeyPress, Qt::Key_1, Qt::ControlModifier);
    QApplication::sendEvent(filter, &back);
    app.processEvents();
    CHECK(editor->hasFocus() && selection(editor, QColor("#001030")));
    QKeyEvent split(QEvent::KeyPress, Qt::Key_Backslash, Qt::ControlModifier);
    QApplication::sendEvent(editor, &split);
    app.processEvents();
    CHECK(window.groupCount() == 2 && !editor->activeView());
    CHECK(selection(editor, QColor("#582154")));
    QApplication::sendEvent(window.editorAt(1), &back);
    app.processEvents();
    CHECK(editor->activeView() && selection(editor, QColor("#001030")));
    CHECK(window.close());
    CHECK(file.open(QIODevice::ReadOnly) && file.readAll() == content);
    return 0;
}
