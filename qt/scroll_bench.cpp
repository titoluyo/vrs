// La instrumentación solo se enlaza con la sonda, fuera del producto.
#include "editor.h"
#include "window.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QPointer>
#include <QWheelEvent>

namespace {
class Probe final : public QApplication {
public:
    using QApplication::QApplication;

    bool notify(QObject *receiver, QEvent *event) override {
        if (!editor || receiver != editor->viewport())
            return QApplication::notify(receiver, event);
        if (event->type() == QEvent::Wheel) {
            const auto *wheel = static_cast<QWheelEvent *>(event);
            if (wheel->angleDelta().y() != 0) {
                if (timer.isValid())
                    overlap = true;
                timer.start();
                const bool result = QApplication::notify(receiver, event);
                delivery = timer.nsecsElapsed();
                return result;
            }
        }
        if (event->type() == QEvent::Paint && timer.isValid()) {
            const auto start = timer.nsecsElapsed();
            const bool result = QApplication::notify(receiver, event);
            const auto end = timer.nsecsElapsed();
            timer.invalidate();
            if (!editor || delivery > start) {
                overlap = true;
                return result;
            }
            const auto position = editor->scrollPosition();
            samples.append(QJsonObject{
                {"row", position.row}, {"clipped", position.clipped},
                {"wheel_ns", delivery}, {"wait_ns", start - delivery}, {"paint_ns", end - start}
            });
            return result;
        }
        return QApplication::notify(receiver, event);
    }

    bool finish(QFile &file) const {
        if (overlap || timer.isValid() || samples.isEmpty())
            return false;
        const auto bytes = QJsonDocument(samples).toJson(QJsonDocument::Compact);
        return file.write(bytes) == bytes.size() && file.flush();
    }

    QPointer<Editor> editor;

private:
    QElapsedTimer timer;
    qint64 delivery = 0;
    QJsonArray samples;
    bool overlap = false;
};
}

int main(int argc, char **argv) {
    Probe app(argc, argv);
    const auto args = app.arguments();
    QFile file(qEnvironmentVariable("VRS_WHEEL_TRACE"));
    if (args.size() != 2 || !file.open(QIODevice::WriteOnly | QIODevice::NewOnly))
        return 2;
    Window window;
    if (!window.openFile(args.at(1)))
        return 1;
    app.editor = window.editorAt(0);
    window.show();
    return app.exec() == 0 && app.finish(file) ? 0 : 1;
}
