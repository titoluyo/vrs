#include "install_check.h"
#include "editor.h"
#include "window.h"
#include <QApplication>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSysInfo>
#include <QTemporaryDir>
#include <QTimer>
#ifdef Q_OS_WIN
#include <windows.h>
#include <string>
#elif defined(Q_OS_MACOS)
#include <mach-o/dyld.h>
#include <cerrno>
#include <sys/sysctl.h>
#endif

namespace {
#ifdef Q_OS_WIN
bool loadedFrom(const wchar_t *name, const QString &expected) {
    const auto module = GetModuleHandleW(name);
    if (!module)
        return false;
    std::wstring path(32768, L'\0');
    const auto length = GetModuleFileNameW(module, path.data(), DWORD(path.size()));
    if (!length || length >= path.size())
        return false;
    path.resize(length);
    return QFileInfo(QString::fromStdWString(path)) == QFileInfo(expected);
}
#elif defined(Q_OS_MACOS)
bool loadedFrom(const QString &expected) {
    const auto target = QFileInfo(expected).canonicalFilePath();
    if (target.isEmpty())
        return false;
    const auto count = _dyld_image_count();
    for (uint32_t i = 0; i < count; ++i) {
        const auto *name = _dyld_get_image_name(i);
        if (name && QFileInfo(QFile::decodeName(name)).canonicalFilePath() == target)
            return true;
    }
    return false;
}
#endif

bool runtimeMatches() {
    const auto platform = QApplication::platformName();
#ifdef Q_OS_WIN
    const QDir bin(QApplication::applicationDirPath());
    return platform == "windows"
        && loadedFrom(L"Qt6Core.dll", bin.filePath("Qt6Core.dll"))
        && loadedFrom(L"Qt6Gui.dll", bin.filePath("Qt6Gui.dll"))
        && loadedFrom(L"Qt6Widgets.dll", bin.filePath("Qt6Widgets.dll"))
        && (loadedFrom(L"qwindows.dll", bin.filePath("../plugins/platforms/qwindows.dll"))
            || loadedFrom(L"qwindows.dll", bin.filePath("platforms/qwindows.dll")));
#elif defined(Q_OS_MACOS)
    const QDir contents(QApplication::applicationDirPath() + "/..");
    return platform == "cocoa"
        && loadedFrom(contents.filePath("Frameworks/QtCore.framework/QtCore"))
        && loadedFrom(contents.filePath("Frameworks/QtGui.framework/QtGui"))
        && loadedFrom(contents.filePath("Frameworks/QtWidgets.framework/QtWidgets"))
        && loadedFrom(contents.filePath("PlugIns/platforms/libqcocoa.dylib"));
#else
    return platform == "offscreen" || platform == "xcb" || platform == "wayland";
#endif
}

// El lanzador proporciona un directorio de trabajo temporal. La comprobación
// manual conserva su comportamiento sin escribir un informe junto al programa.
bool writeReport() {
    if (qEnvironmentVariable("VRS_INSTALL_REPORT") != "1")
        return true;
    QJsonObject data{
        {"qpa", QApplication::platformName()},
        {"qt", QString::fromLatin1(qVersion())},
        {"qt_build", QString::fromLatin1(QT_VERSION_STR)},
        {"qt_arch", QSysInfo::buildCpuArchitecture()},
        {"system_arch", QSysInfo::currentCpuArchitecture()},
        {"product", QSysInfo::productType()},
        {"version", QSysInfo::productVersion()},
        {"kernel", QSysInfo::kernelVersion()},
    };
#ifdef Q_OS_MACOS
    int translated = 0;
    size_t length = sizeof(translated);
    // macOS en equipos Intel anteriores a Rosetta 2 puede no exponer la clave.
    if (sysctlbyname("sysctl.proc_translated", &translated, &length, nullptr, 0) != 0 && errno != ENOENT)
        return false;
    data.insert("translated", translated != 0);
#elif defined(Q_OS_WIN)
#ifdef _MSC_VER
    data.insert("abi", QStringLiteral("msvc"));
#elif defined(__MINGW32__)
    data.insert("abi", QStringLiteral("mingw"));
#else
    data.insert("abi", QStringLiteral("unknown"));
#endif
#endif
    QFile report(QStringLiteral("installation.json"));
    const auto bytes = QJsonDocument(data).toJson(QJsonDocument::Compact);
    return report.open(QIODevice::WriteOnly | QIODevice::NewOnly)
        && report.write(bytes) == bytes.size() && report.flush();
}

int exercise(Window &window, QFile &file, const QByteArray &original) {
    auto *editor = window.editorAt(0);
    if (!editor || window.grab().isNull())
        return 5;
    const auto prefix = QStringLiteral("東京 ");
    window.commit(editor->token(), prefix);
    window.command("workbench.action.files.save");
    const auto expected = prefix.toUtf8() + original;
    if (!file.open(QIODevice::ReadOnly) || file.readAll() != expected)
        return 6;
    file.close();
    if (!window.close())
        return 7;
    return writeReport() ? 0 : 9;
}
}

int checkInstallation() {
    qInfo("VRS Qt %s (%s)", qVersion(), qPrintable(QApplication::platformName()));
    if (!runtimeMatches())
        return 2;
    QTemporaryDir directory;
    if (!directory.isValid())
        return 3;
    const auto bytes = QStringLiteral("é 👩🏽‍💻\r\nsegunda línea\r\n").toUtf8();
    QFile file(directory.filePath(QStringLiteral("edición 例.txt")));
    if (!file.open(QIODevice::WriteOnly | QIODevice::NewOnly) || file.write(bytes) != bytes.size() || !file.flush())
        return 3;
    file.close();
    Window window;
    window.setAttribute(Qt::WA_ShowWithoutActivating);
    if (!window.openFile(file.fileName()))
        return 4;
    window.setEnabled(false);
    window.setAcceptDrops(false);
    window.show();
    int result = 8;
    QTimer::singleShot(0, &window, [&] {
        result = exercise(window, file, bytes);
        QApplication::exit(result);
    });
    const int status = QApplication::exec();
    return status == 0 ? result : status;
}
