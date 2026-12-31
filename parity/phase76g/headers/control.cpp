// Control sin VRS para comprobar los mensajes de Qt Widgets al iniciar Orca.
#include <QApplication>
#include <QLabel>
#include <QTimer>

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QLabel label("Control");
    label.show();
    QTimer::singleShot(3000, &app, &QCoreApplication::quit);
    return app.exec();
}
