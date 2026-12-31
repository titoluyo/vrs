// Emisor de prueba para X11 y Wayland. Solo ofrece copiar URL, nunca modifica su origen.
#include <QApplication>
#include <QDrag>
#include <QMimeData>
#include <QMouseEvent>
#include <QTimer>
#include <QUrl>
#include <QWidget>

class Source final : public QWidget {
    void mouseMoveEvent(QMouseEvent *event) override {
        if (!event->buttons().testFlag(Qt::LeftButton) || started)
            return;
        started = true;
        QList<QUrl> urls;
        for (const auto &path : QApplication::arguments().mid(1))
            urls.append(QUrl::fromLocalFile(path));
        auto *data = new QMimeData;
        data->setUrls(urls);
        auto *drag = new QDrag(this);
        drag->setMimeData(data);
        const auto action = drag->exec(Qt::CopyAction);
        // Xdnd solicita la lista de URL al propietario incluso tras soltar el botón.
        QTimer::singleShot(1500, this, [action] { QApplication::exit(action == Qt::CopyAction ? 0 : 1); });
    }
    bool started = false;
};

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    Source source;
    source.setWindowTitle("VRS drop source");
    source.setGeometry(1300, 300, 120, 100);
    source.show();
    QTimer::singleShot(15000, &app, [] { QApplication::exit(2); });
    return app.exec();
}
