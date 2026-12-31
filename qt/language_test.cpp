#include "window.h"
#include "editor.h"
#include <QAccessible>
#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QKeyEvent>
#include <QLabel>
#include <QListWidget>
#include <QStatusBar>
#include <QTemporaryDir>
#include <QThread>
#include <QToolButton>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
template<class Predicate>
bool until(Window &window, Predicate done) {
    QElapsedTimer timer;
    timer.start();
    while (!done() && timer.elapsed() < 40000) {
        QApplication::processEvents();
        if (!window.statusBar()->currentMessage().isEmpty() && !done()) {
            qWarning() << window.statusBar()->currentMessage();
            return false;
        }
        QThread::msleep(10);
    }
    return done();
}

bool writeFile(const QString &path, const QByteArray &text) {
    QFile file(path);
    return file.open(QIODevice::WriteOnly) && file.write(text) == text.size();
}

void press(QWidget *widget, int code, Qt::KeyboardModifiers modifiers = {}) {
    QKeyEvent key(QEvent::KeyPress, code, modifiers);
    QApplication::sendEvent(widget, &key);
    QApplication::processEvents();
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    const bool invalid = app.arguments().contains("--invalid-workspace");
    QTemporaryDir outer;
    CHECK(outer.isValid());
    CHECK(writeFile(outer.filePath("Cargo.toml"), "[workspace]\nmembers=[]\n"));
    QTemporaryDir dir(outer.filePath("proyecto café 東京-XXXXXX"));
    CHECK(dir.isValid() && QDir(dir.path()).mkdir("src"));
    // Solo el control negativo deja que Cargo busque un workspace en los antecesores.
    QByteArray manifest = invalid ? "" : "[workspace]\n";
    manifest += "[package]\nname='prueba'\nversion='0.1.0'\nedition='2021'\n";
    CHECK(writeFile(dir.filePath("Cargo.toml"), manifest));
    const auto path = dir.filePath("src/lib.rs");
    const QByteArray original("pub fn saludo() {}\n");
    CHECK(writeFile(path, original));
    Window window;
    CHECK(window.openProject(dir.path()));
    CHECK(window.openFile(path));
    window.show();
    window.activateWindow();
    app.processEvents();
    auto *editor = window.editorAt(0);
    auto *indicator = window.findChild<QLabel *>("rustStatus");
    auto *list = window.findChild<QListWidget *>("diagnostics");
    auto *menu = window.findChild<QListWidget *>("suggestions");
    CHECK(list && menu && indicator && !indicator->isVisible());
    window.commit(editor->token(), "fn prueba(){ let _ = \"🌍\"; let x = ; }\n");
    window.command("vrs.toggleRustAnalyzer");
    if (invalid) {
        CHECK(until(window, [&window] {
            return window.statusBar()->currentMessage().startsWith("rust-analyzer · Error · ");
        }));
        CHECK(indicator->isVisible() && !menu->isVisible());
        window.command("vrs.toggleRustAnalyzer");
        auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
        CHECK(text && text->text(0, -1).contains("let x = ;"));
        QFile source(path);
        CHECK(source.open(QIODevice::ReadOnly) && source.readAll() == original);
        return 0;
    }
    CHECK(until(window, [list] { return list->isVisible() && list->count(); }));
    list->setCurrentRow(0);
    list->setFocus();
    editor->setFocus();
    const auto before = editor->cursor();
    press(list, Qt::Key_Return);
    CHECK(window.focusWidget() == editor && before.row == editor->cursor().row
          && before.column == editor->cursor().column);
    list->setFocus();
    auto *secondary = window.findChild<QToolButton *>("toggleSecondary");
    CHECK(secondary && window.focusWidget() == list);
    const bool visible = secondary->isChecked();
    press(list, Qt::Key_B, Qt::ControlModifier | Qt::AltModifier);
    CHECK(window.focusWidget() == list && secondary->isChecked() != visible);
    press(list, Qt::Key_Return);
    CHECK(editor->cursor().row == 0 && editor->cursor().column > 0);
    window.command("undo");
    const QString prefix = "fn llamada(){ let _ = \"🌍\"; salu";
    window.commit(editor->token(), prefix + "(); }\n");
    window.selectAt(editor->token(), {0, size_t(prefix.size())}, false);
    window.command("editor.action.triggerSuggest");
    CHECK(until(window, [menu] { return menu->isVisible() && menu->count(); }));
    const auto matches = menu->findItems("saludo", Qt::MatchStartsWith);
    CHECK(!matches.isEmpty() && window.focusWidget() == menu);
    menu->setCurrentItem(matches.first());
    press(menu, Qt::Key_Return);
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(text && text->text(0, -1).contains("🌍\"; saludo"));
    CHECK(!menu->isVisible() && window.focusWidget() == editor);
    const auto revision = window.progress().revision;
    press(menu, Qt::Key_Tab);
    CHECK(window.focusWidget() == editor && window.progress().revision == revision);
    CHECK(window.statusBar()->currentMessage().isEmpty());
    window.selectAt(editor->token(), {0, size_t(prefix.size())}, false);
    press(editor, Qt::Key_F12);
    CHECK(until(window, [editor] { return editor->cursor().row == 1; }));
    int start = 0, end = 0;
    text->selection(0, &start, &end);
    CHECK(text->text(start, end) == "saludo");
    window.command("vrs.toggleRustAnalyzer");
    CHECK(!menu->isVisible() && !indicator->isVisible());
    QFile source(path);
    CHECK(source.open(QIODevice::ReadOnly) && source.readAll() == original);
    return 0;
}
