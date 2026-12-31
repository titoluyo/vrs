#pragma once

#include <QApplication>
#include <QElapsedTimer>
#include <QJsonArray>
#include <QJsonObject>
#include <QPointer>
#include <QWidget>

// Solo para index-bench. Medir hasta que termina la entrega de Paint al
// área de texto. El compositor y el refresco del monitor quedan fuera.
class IndexProbe final : public QApplication {
public:
    using QApplication::QApplication;

    void send(QWidget *viewport, QObject *editor, QEvent *event, qint64 indexed) {
        target = viewport;
        delivery = -1;
        progress = indexed;
        clock.start();
        QApplication::sendEvent(editor, event);
        delivery = clock.nsecsElapsed();
    }

    bool pending() const { return clock.isValid(); }
    bool valid() const { return !overlap; }
    const QJsonArray &samples() const { return records; }

    bool notify(QObject *receiver, QEvent *event) override {
        if (event->type() != QEvent::Paint || receiver != target || !pending())
            return QApplication::notify(receiver, event);
        const auto start = clock.nsecsElapsed();
        const bool handled = QApplication::notify(receiver, event);
        if (delivery < 0 || delivery > start || !pending() || !target) {
            overlap = true;
            return handled;
        }
        const auto end = clock.nsecsElapsed();
        clock.invalidate();
        records.append(QJsonObject{{"indexed", progress}, {"key_ns", delivery},
                                   {"wait_ns", start - delivery},
                                   {"paint_ns", end - start}});
        return handled;
    }

private:
    QPointer<QWidget> target;
    QElapsedTimer clock;
    qint64 progress = 0;
    qint64 delivery = -1;
    QJsonArray records;
    bool overlap = false;
};
