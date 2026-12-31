// Cambios de pestaña en un grupo. La lectura de Orca se mide por separado.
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
#include <algorithm>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    CHECK(argc == 2);
    const int tabs = QString::fromLocal8Bit(argv[1]).toInt();
    CHECK(tabs >= 2 && tabs <= 64);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    Window window;
    window.show();
    QList<size_t> tokens;
    const auto bytes = QStringLiteral("café 👩🏽‍💻 東京\r\n").repeated(1024).toUtf8();
    for (int i = 0; i < tabs; ++i) {
        QFile file(dir.filePath(QString::number(i) + ".txt"));
        CHECK(file.open(QIODevice::WriteOnly) && file.write(bytes) == bytes.size());
        file.close();
        CHECK(window.openFile(file.fileName()));
        tokens.append(window.editorAt(0)->token());
        app.processEvents();
    }
    const bool reader = QAccessible::isActive();
    QJsonArray elapsed;
    int retained = 0;
    for (int i = 0; i < tabs + 48; ++i) {
        const auto token = tokens[i % tabs];
        QElapsedTimer timer;
        timer.start();
        window.tab(token, vrs::TabAction::Focus);
        app.processEvents();
        QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
        if (i >= tabs)
            elapsed.append(timer.nsecsElapsed());
        auto *editor = window.editorAt(0);
        CHECK(editor->token() == token && editor->activeView() && window.focusWidget() == editor);
        CHECK(QAccessible::isActive() == reader);
        int hidden = 0;
        for (auto *widget : window.findChildren<QAbstractScrollArea *>()) {
            auto *view = dynamic_cast<Editor *>(widget);
            if (view && view != editor) {
                CHECK(!view->isVisible() && !view->isEnabled());
                ++hidden;
            }
        }
        retained = std::max(retained, hidden);
    }
    const QJsonObject result{{"tabs", tabs}, {"reader", reader}, {"qt", qVersion()},
                             {"retained", retained}, {"ns", elapsed}};
    std::puts(QJsonDocument(result).toJson(QJsonDocument::Compact).constData());
    return 0;
}
