// Medir la entrega síncrona al editor. No incluye el repintado del compositor.
#include "editor.h"
#include "window.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QKeyEvent>
#include <QScrollBar>
#include <cstdio>

static qint64 press(Editor *editor, int key, Qt::KeyboardModifiers mods = {}, const QString &text = {}) {
    QKeyEvent event(QEvent::KeyPress, key, mods, text);
    QElapsedTimer timer;
    timer.start();
    QApplication::sendEvent(editor, &event);
    return timer.nsecsElapsed();
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    const auto args = app.arguments();
    if (args.size() != 2)
        return 2;
    QFile file(args.at(1));
    if (!file.open(QIODevice::ReadOnly))
        return 1;
    auto line = QString::fromUtf8(file.readLine());
    if (line.endsWith('\n'))
        line.chop(1);
    if (line.endsWith('\r'))
        line.chop(1);
    const auto bytes = size_t(file.size());
    file.close();
    Window window;
    if (!window.openFile(file.fileName()))
        return 1;
    window.show();
    app.processEvents();
    auto *editor = window.editorAt(0);
    auto *bar = editor->horizontalScrollBar();
    press(editor, Qt::Key_End);
    press(editor, Qt::Key_Home);
    const int full = bar->maximum();
    if (!full || editor->cursor().column != 0)
        return 1;
    QJsonArray results;
    for (int i = 0; i < 12; ++i) {
        const auto edit = press(editor, Qt::Key_X, {}, "x");
        const int immediate = bar->maximum();
        const auto jump = press(editor, Qt::Key_End);
        const int final = bar->maximum();
        if (editor->cursor().column != size_t(line.size() + 1) || window.progress().bytes != bytes + 1)
            return 1;
        press(editor, Qt::Key_Home);
        press(editor, Qt::Key_Z, Qt::ControlModifier);
        const int restored = bar->maximum();
        const auto again = press(editor, Qt::Key_End);
        if (editor->cursor().column != size_t(line.size()) || window.progress().bytes != bytes ||
            bar->maximum() != full)
            return 1;
        results.append(QJsonArray{edit, jump, again, immediate, final, restored, full});
        press(editor, Qt::Key_Home);
    }
    const auto json = QJsonDocument(results).toJson(QJsonDocument::Compact);
    return window.close() && std::puts(json.constData()) >= 0 ? 0 : 1;
}
