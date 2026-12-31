#include "window.h"
#include "editor.h"
#include <QAccessible>
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QInputMethodEvent>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QSignalBlocker>
#include <QTemporaryDir>
#include <QThread>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
void key(QWidget *widget, int code, Qt::KeyboardModifiers mods = {}, const QString &text = {}) {
    QKeyEvent event(QEvent::KeyPress, code, mods, text);
    QApplication::sendEvent(widget, &event);
    QApplication::processEvents();
}

template<class Predicate>
bool until(Predicate done) {
    QElapsedTimer timer;
    timer.start();
    while (!done() && timer.elapsed() < 5000) {
        QApplication::processEvents();
        QThread::msleep(5);
    }
    return done();
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    QFile a(dir.filePath("a.txt"));
    QFile b(dir.filePath(QStringLiteral("n\u0303.txt")));
    CHECK(a.open(QIODevice::WriteOnly) && b.open(QIODevice::WriteOnly));
    CHECK(a.write("original") == 8);
    const auto other = QByteArray(5000, 'x') + "\r\n🦀 café";
    CHECK(b.write(other) == other.size());
    a.close();
    b.close();
    Window window;
    CHECK(window.openProject(dir.path()));
    CHECK(window.openFile(a.fileName()));
    window.show();
    app.processEvents();
    auto *editor = window.editorAt(0);
    auto *query = window.findChild<QLineEdit *>("searchText");
    auto *rows = window.findChild<QListWidget *>("searchHits");
    auto *summary = window.findChild<QLabel *>("searchStatus");
    CHECK(query && rows && summary);
    window.commit(editor->token(), "café\r\ncafé ");
    key(editor, Qt::Key_F, Qt::ControlModifier);
    CHECK(query->isVisible() && !rows->isVisible() && window.focusWidget() == query);
    key(query, Qt::Key_C, {}, "café");
    key(query, Qt::Key_Return);
    CHECK(until([&] { return rows->count() == 2 && editor->cursor().column == 4; }));
    CHECK(editor->cursor().row == 0);
    key(query, Qt::Key_Return, Qt::ShiftModifier);
    // Los resultados y la señal de fin pueden llegar en sondeos distintos.
    // El salto hacia atrás desde la primera fila necesita conocer la última.
    CHECK(until([&] { return rows->currentRow() == 1 && editor->cursor().row == 1; }));
    CHECK(editor->cursor().column == 4 && window.focusWidget() == query);
    key(query, Qt::Key_F, Qt::ControlModifier | Qt::ShiftModifier);
    CHECK(rows->isVisible() && window.focusWidget() == query);
    CHECK(until([&] { return rows->count() == 3; }));
    CHECK(rows->item(2)->text().normalized(QString::NormalizationForm_C).contains("ñ.txt"));
    key(query, Qt::Key_Down);
    key(rows, Qt::Key_End);
    CHECK(rows->currentRow() == 2);
    key(rows, Qt::Key_Return);
    CHECK(window.windowTitle().normalized(QString::NormalizationForm_C).contains("ñ.txt"));
    auto *opened = window.editorAt(0);
    CHECK(window.focusWidget() == opened);
    // La lista sigue visible. No activar la fila por una tecla destinada al foco anterior.
    rows->setCurrentRow(0);
    key(rows, Qt::Key_Return);
    CHECK(window.editorAt(0) == opened && window.focusWidget() == opened);
    key(query, Qt::Key_Escape);
    CHECK(rows->isVisible() && window.focusWidget() == opened);
    key(query, Qt::Key_A, {}, "a");
    QInputMethodEvent commit;
    commit.setCommitString("本");
    QApplication::sendEvent(query, &commit);
    CHECK(!commit.isAccepted() && query->text() == "café" && rows->count() == 3);
    auto *text = QAccessible::queryAccessibleInterface(opened)->textInterface();
    CHECK(text && text->selectionCount() == 1);
    int begin = 0, end = 0;
    text->selection(0, &begin, &end);
    CHECK(text->text(begin, end) == "café");
    // La tecla del bloque numérico debe abrir la fila aun cuando la lista
    // de la plataforma no emita itemActivated al recibir Intro.
    rows->setFocus();
    rows->setCurrentRow(0);
    {
        const QSignalBlocker blocked(rows);
        key(rows, Qt::Key_Enter, Qt::KeypadModifier);
    }
    CHECK(window.windowTitle().contains("a.txt"));
    CHECK(window.editorAt(0)->cursor().row == 0 && window.editorAt(0)->cursor().column == 4);
    CHECK(window.focusWidget() == window.editorAt(0));
    key(window.editorAt(0), Qt::Key_Escape);
    CHECK(!query->isVisible());
    window.command("workbench.action.findInFiles");
    key(query, Qt::Key_X, {}, "x");
    key(query, Qt::Key_Return, Qt::ShiftModifier);
    key(query, Qt::Key_Escape);
    CHECK(summary->text().contains("Cancelada"));
    CHECK(query->isVisible() && window.focusWidget() == query);
    key(query, Qt::Key_Escape);
    CHECK(!query->isVisible());
    // Tres lotes de búsqueda. Solicitar el último resultado desde el campo
    // antes de que el panel haya podido recoger las 257 coincidencias.
    editor = window.editorAt(0);
    window.commit(editor->token(), QStringLiteral("z\r\n").repeated(257));
    key(editor, Qt::Key_F, Qt::ControlModifier);
    key(query, Qt::Key_Z, {}, "z");
    // Un solo sondeo no puede recoger las 257 filas. Salir antes del siguiente.
    const auto cursor = editor->cursor();
    QKeyEvent last(QEvent::KeyPress, Qt::Key_Return, Qt::ShiftModifier);
    QApplication::sendEvent(query, &last);
    CHECK(rows->count() < 257);
    editor->setFocus();
    CHECK(window.focusWidget() == editor);
    CHECK(until([&] { return rows->count() == 257; }));
    CHECK(window.focusWidget() == editor);
    CHECK(editor->cursor().row == cursor.row && editor->cursor().column == cursor.column);
    CHECK(rows->currentRow() == -1);
    key(editor, Qt::Key_F, Qt::ControlModifier);
    CHECK(window.focusWidget() == query && rows->count() < 257);
    key(query, Qt::Key_Return, Qt::ShiftModifier);
    CHECK(until([&] { return rows->count() == 257 && rows->currentRow() == 256; }));
    CHECK(editor->cursor().row == 256 && editor->cursor().column == 1);
    CHECK(window.focusWidget() == query);
    // La última fila disponible aún no es el final de la consulta.
    // Una nueva orden sustituye el salto pendiente y espera al lote siguiente.
    key(query, Qt::Key_F, Qt::ControlModifier);
    QApplication::sendEvent(query, &last);
    CHECK(until([&] { return rows->count() > 0; }));
    const int partial = rows->count();
    CHECK(partial < 257);
    rows->setCurrentRow(partial - 1);
    QKeyEvent next(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(query, &next);
    CHECK(rows->currentRow() == partial - 1);
    CHECK(until([&] { return rows->count() == 257 && rows->currentRow() == partial; }));
    CHECK(editor->cursor().row == size_t(partial) && editor->cursor().column == 1);
    CHECK(window.focusWidget() == query);
    CHECK(a.open(QIODevice::ReadOnly) && a.readAll() == "original");
    CHECK(b.open(QIODevice::ReadOnly) && b.readAll() == other);
    return 0;
}
