#include "install_check.h"
#include "window.h"
#include <QApplication>
#include <QFileInfo>
#include <QSettings>

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    const auto paths = app.arguments();
    if (paths.size() == 2 && paths.at(1) == "--check-install")
        return checkInstallation();
    QSettings preferences(QSettings::IniFormat, QSettings::UserScope, "vrs", "vrs-qt");
    preferences.setFallbacksEnabled(false);
    Window window(&preferences);
    bool options = true;
    for (qsizetype i = 1; i < paths.size(); ++i) {
        const auto &path = paths[i];
        if (options && path == "--")
            options = false;
        else if (options && path == "--extension") {
            if (++i >= paths.size()) {
                qWarning("Falta la carpeta de la extensión");
                return 2;
            }
            if (!window.importExtension(paths[i]))
                return 1;
        } else if (QFileInfo(path).isDir())
            window.openProject(path);
        else
            window.openFile(path);
    }
    window.show();
    return app.exec();
}
