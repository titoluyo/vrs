#include <stdexcept>
#include "lab-qt/src/lib.rs.h"
#include <QKeyEvent>
#ifdef QUICK
#include <QGuiApplication>
#include <QQmlContext>
#include <QQuickView>
using Application = QGuiApplication;
using Base = QQuickView;
#else
#include <QApplication>
#include <QPainter>
#include <QWidget>
using Application = QApplication;
using Base = QWidget;
#endif

class Bench final : public Base {
    rust::Box<Scene> state = load();
    rust::Vec<Cell> items = cells(*state);

    static QString label(const Cell &item) {
        return QString::fromUtf8(item.text.data(), item.text.size());
    }

    void refresh() {
#ifdef QUICK
        QVariantList model;
        for (const auto &item : items) {
            model.append(QVariantMap{
                {"left", item.x}, {"top", item.y}, {"w", item.w}, {"h", item.h},
                {"bg", QColor::fromRgb(item.bg)}, {"fg", QColor::fromRgb(item.fg)},
                {"label", label(item)}, {"mono", item.mono}});
        }
        rootContext()->setContextProperty("itemsModel", model);
#else
        update();
#endif
    }

    void keyPressEvent(QKeyEvent *event) override {
        if (event->isAutoRepeat()) return;
        try {
            if (::apply(*state, event->text().toStdString())) {
                items = cells(*state);
                refresh();
            }
        } catch (const std::exception &error) {
            qCritical("%s", error.what());
            QCoreApplication::exit(1);
        }
    }

#ifndef QUICK
    void paintEvent(QPaintEvent *) override {
        QPainter painter(this);
        for (const auto &item : items) {
            QRect rect(item.x, item.y, item.w, item.h);
            painter.fillRect(rect, QColor::fromRgb(item.bg));
            QFont font(item.mono ? "DejaVu Sans Mono" : "DejaVu Sans");
            font.setPixelSize(item.mono ? 14 : 13);
            painter.setFont(font);
            painter.setPen(QColor::fromRgb(item.fg));
            painter.drawText(rect, Qt::AlignLeft | Qt::AlignVCenter, label(item));
        }
    }
#endif

public:
    Bench() {
        refresh();
#ifdef QUICK
        setSource(QUrl::fromLocalFile(QCoreApplication::applicationDirPath() + "/Scene.qml"));
        if (status() != QQuickView::Ready) throw std::runtime_error("Scene.qml");
        setTitle("lab-quick");
#else
        setWindowTitle("lab-widgets");
#endif
        resize(1280, 800);
    }
};

int main(int argc, char **argv) try {
    Application app(argc, argv);
    Bench window;
    window.show();
    return app.exec();
} catch (const std::exception &error) {
    qCritical("%s", error.what());
    return 1;
}
