#pragma once

#include "index_thread.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QJsonArray>
#include <QJsonObject>
#include <QPointer>
#include <QWidget>

// Solo para las sondas de laboratorio. Medir hasta que termina la entrega de Paint al
// área de texto. El compositor y el refresco del monitor quedan fuera.
class IndexProbe final : public QApplication {
public:
    using QApplication::QApplication;

    void send(QWidget *viewport, QObject *editor, QEvent *event, qint64 indexed) {
        target = viewport;
        delivery = -1;
        progress = indexed;
        clock.start();
        usage.start();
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
        QJsonObject sample;
        usage.finish(sample);
        const auto end = clock.nsecsElapsed();
        clock.invalidate();
        sample.insert("indexed", progress);
        sample.insert("key_ns", delivery);
        sample.insert("wait_ns", start - delivery);
        sample.insert("paint_ns", end - start);
        records.append(sample);
        return handled;
    }

private:
    QPointer<QWidget> target;
    QElapsedTimer clock;
    IndexThread usage;
    qint64 progress = 0;
    qint64 delivery = -1;
    QJsonArray records;
    bool overlap = false;
};
