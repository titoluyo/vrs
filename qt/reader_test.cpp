#include "reader_test.h"
#include "window.h"
#include "editor.h"
#include <QAccessible>
#include <QApplication>
#include <QEventLoop>
#include <QFile>
#include <QTemporaryDir>
#include <QTextBoundaryFinder>
#include <QTimer>
#ifdef Q_OS_WIN
#include <QProcess>
#endif

namespace {
#ifdef Q_OS_WIN
int client(Window &window, bool second) {
    // Las llamadas del proveedor de UI Automation necesitan el hilo de Widgets libre.
    QProcess process;
    QEventLoop loop;
    process.setProcessChannelMode(QProcess::ForwardedChannels);
    QObject::connect(&process, &QProcess::finished, &loop, &QEventLoop::quit);
    QTimer::singleShot(12000, &loop, &QEventLoop::quit);
    process.start(QCoreApplication::applicationFilePath(),
                  {"--uia-reader", QString::number(window.winId()), QString::number(int(second))});
    CHECK_READER(process.waitForStarted(3000));
    if (process.state() != QProcess::NotRunning)
        loop.exec();
    CHECK_READER(process.state() == QProcess::NotRunning);
    CHECK_READER(process.exitStatus() == QProcess::NormalExit && process.exitCode() == 0);
    return 0;
}
#endif

int checkBoundaries(QAccessibleTextInterface *text, const QString &value, const QString &initial) {
    int start = -1, end = -1;
    for (auto boundary : {QAccessible::LineBoundary, QAccessible::ParagraphBoundary,
                          QAccessible::NoBoundary, QAccessible::CharBoundary,
                          QAccessible::WordBoundary, QAccessible::SentenceBoundary}) {
        // Contrastar con el algoritmo general del SDK, incluso entre sustitutos y en CRLF.
        for (int at = -3; at <= value.size() + 1; ++at) {
            // El algoritmo base de Qt requiere convertir -2 en la posición del cursor.
            const int pos = at == -2 ? text->cursorPosition() : at;
            int left = -1, right = -1;
            // En Qt 6.8.2 el algoritmo de referencia puede no terminar
            // en un separador inicial o al final de una palabra u oración.
            QString expected;
            if (boundary == QAccessible::WordBoundary && pos == 0) {
                expected = initial;
                left = 0;
                right = int(initial.size());
            } else if ((pos == -1 || pos == value.size()) && boundary == QAccessible::WordBoundary) {
                QTextBoundaryFinder finder(QTextBoundaryFinder::Word, value);
                finder.toEnd();
                if (!(finder.boundaryReasons() & QTextBoundaryFinder::EndOfItem))
                    expected = text->QAccessibleTextInterface::textAtOffset(pos, boundary, &left, &right);
            } else if (boundary != QAccessible::SentenceBoundary || (pos != -1 && pos != value.size())) {
                expected = text->QAccessibleTextInterface::textAtOffset(pos, boundary, &left, &right);
            }
            CHECK_READER(text->textAtOffset(at, boundary, &start, &end) == expected);
            CHECK_READER(start == left && end == right);
            const auto previous = text->QAccessibleTextInterface::textBeforeOffset(
                pos, boundary, &left, &right);
            // Qt 6.8.2 devuelve (-1, 0) dentro de la primera unidad.
            // Exigir el intervalo ausente completo, como en Qt 6.10.3.
            if (previous.isEmpty() && left == -1 && right == 0)
                right = -1;
            CHECK_READER(text->textBeforeOffset(at, boundary, &start, &end) == previous);
            CHECK_READER(start == left && end == right);
            const auto following = text->QAccessibleTextInterface::textAfterOffset(
                pos, boundary, &left, &right);
            CHECK_READER(text->textAfterOffset(at, boundary, &start, &end) == following);
            CHECK_READER(start == left && end == right);
        }
    }
    return 0;
}

int inspect(Window &window, bool second) {
    QApplication::processEvents();
    const auto sample = sampleFor(second);
    auto *editor = window.editorAt(0);
    CHECK_READER(editor && editor->isVisible() && window.focusWidget() == editor);
    auto *node = QAccessible::queryAccessibleInterface(editor);
    CHECK_READER(node && node->role() == QAccessible::EditableText && node->state().multiLine);
    CHECK_READER(sample.matchesName(node->text(QAccessible::Name)));
    auto *text = node->textInterface();
    CHECK_READER(text && text->text(0, -1) == sample.text && text->selectionCount() == 1);
    int start = -1, end = -1;
    text->selection(0, &start, &end);
    CHECK_READER(start == sample.start() && end == sample.end());
    CHECK_READER(text->text(start, end) == sample.selection);
    CHECK_READER(checkBoundaries(text, sample.text, second ? "a" : "uno") == 0);
    CHECK_READER(text->selectionCount() == 1);
#ifdef Q_OS_MACOS
    if (QApplication::platformName() == "cocoa")
        return readCocoa(window.winId(), sample);
#elif defined(Q_OS_WIN)
    if (QApplication::platformName() == "windows")
        return client(window, second);
#endif
    return 0;
}

int complexBoundaries(const QTemporaryDir &dir) {
    Window window;
    const auto value = QStringLiteral("👩🏽‍💻e\u0301\r\n\n🇪🇸🇨🇱\nאבג أَ e\u0301\r\n👩🏽‍💻"
                                      "\nfoo_bar 3.5. Uno!\r\n   \n\n...\n\n\nfin");
    QFile file(dir.filePath("clusters.txt"));
    CHECK_READER(file.open(QIODevice::WriteOnly | QIODevice::NewOnly));
    const auto bytes = value.toUtf8();
    CHECK_READER(file.write(bytes) == bytes.size());
    file.close();
    CHECK_READER(window.openFile(file.fileName()));
    auto *node = QAccessible::queryAccessibleInterface(window.editorAt(0));
    CHECK_READER(node && node->textInterface());
    auto *text = node->textInterface();
    const auto initial = QStringLiteral("👩🏽‍💻");
    for (auto boundary : {QAccessible::CharBoundary, QAccessible::WordBoundary,
                          QAccessible::SentenceBoundary}) {
        for (int at = 0; at < initial.size(); ++at) {
            int start = 7, end = 9;
            CHECK_READER(text->textBeforeOffset(at, boundary, &start, &end).isEmpty());
            CHECK_READER(start == -1 && end == -1);
        }
    }
    CHECK_READER(text->cursorPosition() == 0);
    CHECK_READER(checkBoundaries(text, value, initial) == 0);
    const int head = int(value.indexOf("foo_bar"));
    const int anchor = head + 7;
    CHECK_READER(head > 0);
    text->setSelection(0, anchor, head);
    CHECK_READER(text->cursorPosition() == head);
    CHECK_READER(checkBoundaries(text, value, initial) == 0);
    int start, end;
    text->selection(0, &start, &end);
    CHECK_READER(start == head && end == anchor && text->cursorPosition() == head);
    text->setCursorPosition(int(value.size()));
    CHECK_READER(text->cursorPosition() == value.size());
    CHECK_READER(checkBoundaries(text, value, initial) == 0);
    CHECK_READER(text->selectionCount() == 0 && text->cursorPosition() == value.size());
    CHECK_READER(window.close());
    CHECK_READER(file.open(QIODevice::ReadOnly) && file.readAll() == bytes);
    return 0;
}

int separatedWords(const QTemporaryDir &dir) {
    const auto gap = QStringLiteral("...\r\n\n").repeated(4096);
    const auto bytes = (QStringLiteral("uno") + gap + QStringLiteral("dos")).toUtf8();
    QFile file(dir.filePath("gap.txt"));
    CHECK_READER(file.open(QIODevice::WriteOnly | QIODevice::NewOnly));
    CHECK_READER(file.write(bytes) == bytes.size());
    file.close();
    Window window;
    CHECK_READER(window.openFile(file.fileName()));
    auto *node = QAccessible::queryAccessibleInterface(window.editorAt(0));
    CHECK_READER(node && node->textInterface());
    auto *text = node->textInterface();
    const int middle = 3 + int(gap.size() / 2);
    const int last = 3 + int(gap.size());
    int left, right;
    CHECK_READER(text->textAtOffset(middle, QAccessible::WordBoundary, &left, &right) == gap);
    CHECK_READER(left == 3 && right == last);
    CHECK_READER(text->textBeforeOffset(middle, QAccessible::WordBoundary, &left, &right) == "uno");
    CHECK_READER(left == 0 && right == 3);
    CHECK_READER(text->textAfterOffset(middle, QAccessible::WordBoundary, &left, &right) == "dos");
    CHECK_READER(left == last && right == last + 3);
    CHECK_READER(window.close());
    return 0;
}

int exercise() {
    QTemporaryDir dir;
    CHECK_READER(dir.isValid());
    CHECK_READER(complexBoundaries(dir) == 0);
    CHECK_READER(separatedWords(dir) == 0);
    Window window;
    for (bool second : {false, true}) {
        const auto sample = sampleFor(second);
        QFile file(dir.filePath(sample.diskName()));
        CHECK_READER(file.open(QIODevice::WriteOnly | QIODevice::NewOnly));
        const auto bytes = sample.text.toUtf8();
        CHECK_READER(file.write(bytes) == bytes.size() && file.flush());
        file.close();
        CHECK_READER(window.openFile(file.fileName()));
        if (!second) {
            window.show();
            window.activateWindow();
        }
        window.apply(window.editorAt(0)->token(), sample.start(), sample.end(), false);
        CHECK_READER(inspect(window, second) == 0);
    }
    // La primera vista se reconstruye a partir de la selección guardada en Rust.
    window.command("workbench.action.closeActiveEditor");
    CHECK_READER(inspect(window, false) == 0);
    CHECK_READER(window.close());
    for (bool second : {false, true}) {
        const auto sample = sampleFor(second);
        QFile file(dir.filePath(sample.diskName()));
        CHECK_READER(file.open(QIODevice::ReadOnly) && file.readAll() == sample.text.toUtf8());
    }
    return 0;
}
}

int main(int argc, char **argv) {
#ifdef Q_OS_WIN
    if (argc == 4 && QByteArray(argv[1]) == "--uia-reader") {
        const auto handle = QByteArray(argv[2]).toULongLong();
        CHECK_READER(handle && (QByteArray(argv[3]) == "0" || QByteArray(argv[3]) == "1"));
        return readWindows(handle, sampleFor(QByteArray(argv[3]) == "1"));
    }
#endif
    QApplication app(argc, argv);
    if (app.arguments().contains("--native")) {
#ifdef Q_OS_MACOS
        CHECK_READER(app.platformName() == "cocoa");
#elif defined(Q_OS_WIN)
        CHECK_READER(app.platformName() == "windows");
#else
        return 2;
#endif
    }
    app.setQuitOnLastWindowClosed(false);
    int result = 1;
    QTimer::singleShot(0, &app, [&] {
        result = exercise();
        app.quit();
    });
    app.exec();
    return result;
}
