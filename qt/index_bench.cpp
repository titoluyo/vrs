// Sonda de indexación de documentos sintéticos. Solo se enlaza en el laboratorio.
#include "editor.h"
#include "index_latency.h"
#include "window.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <QKeyEvent>
#include <QScrollBar>
#include <QTemporaryDir>
#include <QTimer>
#include <cstdio>

namespace {
constexpr int bytes = 10 * 1024 * 1024;

bool createFile(const QString &path, int width) {
    QFile file(path);
    if (!file.open(QIODevice::WriteOnly | QIODevice::NewOnly))
        return false;
    const auto word = QStringLiteral("café é 東京 🌍 ").toUtf8();
    const auto suffix = word.repeated((width - 9) / word.size()) +
                        QByteArray((width - 9) % word.size(), '.') + "\r\n";
    for (int i = 0; i < bytes / width; ++i) {
        const auto row = QByteArray::number(i).rightJustified(6, '0') + ' ' + suffix;
        if (file.write(row) != width)
            return false;
    }
    return file.flush();
}

class Paints final : public QObject {
public:
    int count = 0;
    bool eventFilter(QObject *, QEvent *event) override {
        if (event->type() == QEvent::Paint)
            ++count;
        return false;
    }
};

bool edit(Editor &pane, bool undo, IndexProbe *probe = nullptr, qint64 indexed = 0) {
    QKeyEvent key(QEvent::KeyPress, undo ? Qt::Key_Z : Qt::Key_X,
                  undo ? Qt::ControlModifier : Qt::NoModifier, undo ? QString() : QStringLiteral("x"));
    if (probe)
        probe->send(pane.viewport(), &pane, &key, indexed);
    else
        QApplication::sendEvent(&pane, &key);
    const auto at = pane.cursor();
    return at.row == 0 && at.column == (undo ? 0u : 1u);
}
}

int main(int argc, char **argv) {
    IndexProbe app(argc, argv);
    const auto args = app.arguments();
    const int width = args.value(1).toInt();
    const bool typing = args.value(2) == "edit";
    const bool latency = args.value(2) == "latency";
    if (args.size() != 3 || (width != 128 && width != 65536) ||
        (!typing && !latency && args.at(2) != "idle"))
        return 2;
    QTemporaryDir dir;
    const auto path = dir.filePath("index.txt");
    if (!dir.isValid() || !createFile(path, width))
        return 1;

    Window window;
    QElapsedTimer clock;
    clock.start();
    if (!window.openFile(path))
        return 1;
    const auto start = window.progress();
    if (start.bytes != bytes || start.indexed == 0 || start.indexed >= start.bytes)
        return 1;
    auto *pane = window.editorAt(0);
    Paints paints;
    pane->viewport()->installEventFilter(&paints);
    window.show();
    const auto opened = clock.elapsed();
    qint64 next = opened + 50;
    int keys = 0;
    qint64 scrolled = 0;
    qint64 finished = 0;
    constexpr int perPhase = 20;
    QTimer poll;
    poll.setTimerType(Qt::PreciseTimer);
    QObject::connect(&poll, &QTimer::timeout, &app, [&] {
        const auto state = window.progress();
        const auto elapsed = clock.elapsed();
        if (elapsed > 30000 || state.bytes != size_t(bytes + keys % 2)) {
            app.exit(1);
            return;
        }
        if (latency) {
            const bool complete = state.indexed == state.bytes;
            if (!app.valid() || (complete && keys < perPhase)) {
                app.exit(1);
                return;
            }
            if (complete && !finished)
                finished = elapsed;
            if (!paints.count || app.pending() || (keys >= perPhase && !complete))
                return;
            if (keys == 2 * perPhase) {
                app.exit(state.lines == bytes / width + 1u && app.samples().size() == keys ? 0 : 1);
                return;
            }
            if (elapsed >= next) {
                if (!edit(*pane, keys % 2 != 0, &app, qint64(state.indexed)))
                    app.exit(1);
                ++keys;
                next = elapsed + 40;
            }
            return;
        }
        if (state.indexed == state.bytes) {
            finished = elapsed;
            app.exit(state.lines == bytes / width + 1u && scrolled && (!typing || keys) ? 0 : 1);
            return;
        }
        if (!scrolled && state.indexed >= bytes / 2) {
            auto *bar = pane->verticalScrollBar();
            bar->triggerAction(QAbstractSlider::SliderSingleStepAdd);
            if (pane->scrollPosition().row != 1) {
                app.exit(1);
                return;
            }
            scrolled = elapsed;
            return;
        }
        if (scrolled && pane->scrollPosition().row != 0) {
            pane->verticalScrollBar()->triggerAction(QAbstractSlider::SliderToMinimum);
            if (pane->scrollPosition().row != 0) {
                app.exit(1);
                return;
            }
        }
        if (typing && elapsed >= next) {
            if (!edit(*pane, keys % 2 != 0))
                app.exit(1);
            ++keys;
            next = elapsed + 50;
        }
    });
    poll.start(10);
    if (app.exec() || !finished || !paints.count || (keys % 2 && !edit(*pane, true)))
        return 1;
    if (window.progress().bytes != bytes || !window.close())
        return 1;
    QJsonObject result{{"qpa", app.platformName()}, {"width", width}, {"mode", args.at(2)},
                       {"open_ms", opened}, {"complete_ms", finished},
                       {"keys", keys}, {"paints", paints.count}};
    if (latency) {
        result.insert("samples", app.samples());
        result.insert("qt", qVersion());
    } else {
        result.insert("scroll_ms", scrolled);
    }
    return std::puts(QJsonDocument(result).toJson(QJsonDocument::Compact).constData()) < 0 ? 1 : 0;
}
