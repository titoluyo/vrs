#include "window.h"
#include "editor.h"
#include <QAccessible>
#include <QApplication>
#include <QFile>
#include <QInputMethodEvent>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QTemporaryDir>
#include <QToolButton>
#include <QPushButton>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

// El resaltado de las filas que entran por cada extremo depende del
// contexto anterior. Comparar la vista conservada con una carga disjunta.
static int scrollSyntax(const QString &path) {
    QFile source(path);
    CHECK(source.open(QIODevice::WriteOnly));
    for (int row = 0; row < 220; ++row) {
        auto line = QByteArray("let v") + QByteArray::number(row) + " = 17;";
        if (row % 7 == 1)
            line += " /* comentario";
        if (row % 7 == 4)
            line.prepend(" */ ");
        line += "\r\n";
        CHECK(source.write(line) == line.size());
    }
    source.close();
    Window window;
    CHECK(window.openFile(path));
    window.show();
    QApplication::processEvents();
    auto *editor = window.editorAt(0);
    CHECK(editor && editor->pageSize() > 4 && editor->pageSize() < 120);
    const auto at = [editor](int row) {
        editor->restoreScroll({0, row, 3});
        return editor->viewport()->grab().toImage();
    };
    const auto original = at(17);
    CHECK(!original.isNull() && at(20) != original);
    CHECK(at(17) == original);
    CHECK(at(14) != original && at(17) == original);
    CHECK(at(160) != original && at(17) == original);
    CHECK(editor->cursor().row == 0 && window.close());
    return 0;
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid() && app.arguments().size() == 2);
    CHECK(scrollSyntax(dir.filePath("scroll.rs")) == 0);
    QFile source(dir.filePath("demo.rs"));
    CHECK(source.open(QIODevice::WriteOnly));
    const QByteArray initial("fn main() {}\r\n");
    CHECK(source.write(initial) == initial.size());
    source.close();
    Window window;
    CHECK(window.openFile(source.fileName()));
    window.show();
    CHECK(window.importExtension(app.arguments().at(1)));
    app.processEvents();
    auto *editor = window.editorAt(0);
    const auto background = [editor] {
        const auto image = editor->viewport()->grab().toImage();
        return image.pixelColor(image.width() / 2, image.height() / 2);
    };
    CHECK(background() == QColor("#10152c"));
    CHECK(!window.importExtension(dir.path()));
    CHECK(background() == QColor("#10152c"));
    window.command("workbench.view.extensions");
    auto *resources = window.findChild<QListWidget *>("resources");
    CHECK(resources && resources->isVisible());
    auto *filter = window.findChild<QLineEdit *>("extensions");
    auto *installed = window.findChild<QPushButton *>("installed");
    auto *count = window.findChild<QLabel *>("installedCount");
    auto *empty = window.findChild<QLabel *>("emptyResources");
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(filter && text && installed && installed->isChecked() && count && empty);
    CHECK(count->text() == "1" && !empty->isVisible());
    const auto first = QPersistentModelIndex(resources->model()->index(0, 0));
    const auto revision = window.progress().revision;
    auto activate = [resources](const QString &label) {
        const auto matches = resources->findItems(label, Qt::MatchContains);
        if (matches.size() != 1)
            return false;
        if (resources->isVisible())
            resources->setFocus();
        resources->setCurrentItem(matches.first());
        QKeyEvent event(QEvent::KeyPress, Qt::Key_Return, Qt::NoModifier);
        QApplication::sendEvent(resources, &event);
        QApplication::processEvents();
        return true;
    };
    QKeyEvent down(QEvent::KeyPress, Qt::Key_Down, Qt::NoModifier);
    filter->setText("no existe");
    QApplication::sendEvent(filter, &down);
    CHECK(empty->isVisible() && !resources->isVisible() && window.focusWidget() == filter);
    filter->setText("vrs.aurora");
    QApplication::sendEvent(filter, &down);
    CHECK(resources->isVisible() && window.focusWidget() == filter);
    CHECK(!resources->item(0)->isHidden() && resources->item(0)->flags() == Qt::NoItemFlags);
    filter->setText("HOLA");
    CHECK(first.isValid() && !empty->isVisible() && resources->isVisible());
    // Una selección tardía puede señalar una fila excluida por el filtro.
    CHECK(activate("Prueba unitaria"));
    CHECK(text->text(0, -1) == QString::fromUtf8(initial) && window.progress().revision == revision);
    CHECK(activate("Restaurar tema"));
    CHECK(background() == QColor("#10152c"));
    installed->click();
    CHECK(!resources->isVisible() && !empty->isVisible());
    CHECK(activate("Saludo"));
    CHECK(window.progress().revision == revision);
    installed->click();
    CHECK(resources->isVisible() && filter->text() == "HOLA");
    filter->setFocus();
    filter->setText("testfn");
    QApplication::sendEvent(filter, &down);
    CHECK(window.focusWidget() == resources && resources->currentItem());
    CHECK(resources->currentItem()->text().contains("Prueba unitaria"));
    // La lista sigue visible y la fila habilitada después de Ctrl+1.
    QKeyEvent back(QEvent::KeyPress, Qt::Key_1, Qt::ControlModifier);
    QApplication::sendEvent(resources, &back);
    CHECK(window.focusWidget() == editor);
    CHECK(resources->isVisible());
    const auto lateCommit = [&](const QString &value) {
        QInputMethodEvent commit;
        commit.setCommitString(value);
        QApplication::sendEvent(filter, &commit);
        return !commit.isAccepted() && filter->text() == "testfn" && window.focusWidget() == editor;
    };
    CHECK(lateCommit("東京") && resources->isVisible());
    CHECK(first.isValid() && resources->currentItem());
    const auto toggle = [&window] { window.command("workbench.action.toggleSidebarVisibility"); };
    toggle();
    CHECK(!resources->isVisible());
    CHECK(lateCommit("🌍"));
    toggle();
    CHECK(first.isValid() && resources->isVisible() && resources->currentItem());
    CHECK(resources->currentItem()->text().contains("Prueba unitaria"));
    QKeyEvent late(QEvent::KeyPress, Qt::Key_Return, Qt::NoModifier);
    QApplication::sendEvent(resources, &late);
    CHECK(window.progress().revision == revision && text->text(0, -1) == QString::fromUtf8(initial));
    QApplication::sendEvent(filter, &down);
    CHECK(window.focusWidget() == editor);
    auto *add = window.findChild<QToolButton *>("importExtension");
    CHECK(add);
    for (QWidget *button : QList<QWidget *>{installed, add}) {
        button->setFocus();
        CHECK(window.focusWidget() == button);
        QApplication::sendEvent(button, &back);
        CHECK(window.focusWidget() == editor && window.progress().revision == revision);
        button->setFocus();
        QKeyEvent escape(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
        QApplication::sendEvent(button, &escape);
        CHECK(window.focusWidget() == editor && filter->text() == "testfn");
    }
    filter->setFocus();
    QApplication::sendEvent(filter, &down);
    CHECK(window.focusWidget() == resources);
    QKeyEvent repeated(QEvent::KeyPress, Qt::Key_Return, Qt::NoModifier, {}, true);
    QKeyEvent modified(QEvent::KeyPress, Qt::Key_Return, Qt::ControlModifier);
    QApplication::sendEvent(resources, &repeated);
    QApplication::sendEvent(resources, &modified);
    CHECK(window.progress().revision == revision);
    QKeyEvent enter(QEvent::KeyPress, Qt::Key_Enter, Qt::KeypadModifier);
    QApplication::sendEvent(resources, &enter);
    app.processEvents();
    CHECK(window.progress().revision == revision + 1);
    filter->clear();
    CHECK(text && text->selectionCount() == 1);
    int begin = 0, end = 0;
    text->selection(0, &begin, &end);
    CHECK(text->text(begin, end) == "nombre");
    window.command("undo");
    CHECK(text->text(0, -1) == QString::fromUtf8(initial));
    window.commit(editor->token(), "hola");
    QKeyEvent tab(QEvent::KeyPress, Qt::Key_Tab, Qt::NoModifier, "\t");
    QApplication::sendEvent(editor, &tab);
    CHECK(text->text(0, -1).startsWith("println!(\"Hola 🌍\");"));
    CHECK(activate("Restaurar tema"));
    CHECK(background() == QColor("#1f1f1f"));
    CHECK(source.open(QIODevice::ReadOnly) && source.readAll() == initial);
    // Ctrl+B vuelve a mostrar la barra sin invocar la orden Extensiones.
    filter->setText("testfn");
    toggle();
    CHECK(!resources->isVisible());
    QFile plain(dir.filePath("plain.txt"));
    CHECK(plain.open(QIODevice::WriteOnly));
    plain.close();
    CHECK(window.openFile(plain.fileName()));
    toggle();
    CHECK(empty->isVisible() && !resources->isVisible() && count->text() == "1");
    toggle();
    CHECK(window.openFile(source.fileName()));
    toggle();
    CHECK(resources->isVisible() && !empty->isVisible() && filter->text() == "testfn");
    window.command("workbench.action.splitEditor");
    CHECK(window.groupCount() == 2 && window.focusWidget() == window.editorAt(1));
    installed->setFocus();
    QKeyEvent escape(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
    QApplication::sendEvent(installed, &escape);
    CHECK(window.focusWidget() == window.editorAt(1));
    add->setFocus();
    QApplication::sendEvent(add, &back);
    CHECK(window.focusWidget() == window.editorAt(0) && filter->text() == "testfn");
    return 0;
}
