#include "window.h"
#include "shortcut_key.h"
#include "editor.h"
#include <QAccessible>
#include <QApplication>
#include <QStringList>
#include <QClipboard>
#include <QFile>
#include <QInputMethodEvent>
#include <QKeyEvent>
#include <QElapsedTimer>
#include <QOperatingSystemVersion>
#include <QJsonDocument>
#include <QJsonObject>
#include <QToolButton>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMouseEvent>
#include <QMimeData>
#include <QPointer>
#include <QScrollBar>
#include <QStatusBar>
#include <QTreeWidget>
#include <QTemporaryDir>
#include <cstdio>
#include <functional>
#include <utility>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

static void key(QWidget *target, int code, Qt::KeyboardModifiers mods = {}, const QString &text = {}) {
    QKeyEvent event(QEvent::KeyPress, code, mods, text);
    QApplication::sendEvent(target, &event);
    QApplication::processEvents();
}

// Entregar al editor eventos encolados antes de enfocar la barra lateral.
// La vista sigue activa en el modelo, pero el destinatario ya es otro.
static int lateInput(Window &window, Editor *editor, QLineEdit *filter,
                     QAccessibleTextInterface *text, const QString &original) {
    const auto before = window.progress().revision;
    auto *clipboard = QGuiApplication::clipboard();
    const auto intact = [&] {
        return window.focusWidget() == filter && window.progress().revision == before
            && text->text(0, -1) == original && text->selectionCount() == 1
            && editor->inputMethodQuery(Qt::ImCurrentSelection).toString() == "001"
            && !editor->composing() && clipboard->text() == "BASE";
    };
    CHECK(editor->activeView() && intact());
    QInputMethodEvent commit;
    commit.setCommitString("本");
    QApplication::sendEvent(editor, &commit);
    CHECK(intact() && !commit.isAccepted());
    QInputMethodEvent amend;
    amend.setCommitString("字", 0, 3);
    QApplication::sendEvent(editor, &amend);
    CHECK(intact() && !amend.isAccepted());
    QInputMethodEvent preedit("ほん", {});
    QApplication::sendEvent(editor, &preedit);
    CHECK(intact() && !preedit.isAccepted());
    key(editor, Qt::Key_X, Qt::ControlModifier);
    CHECK(intact());
    key(editor, Qt::Key_V, Qt::ControlModifier);
    CHECK(intact());
    key(editor, Qt::Key_A, {}, "a");
    CHECK(intact());
    return 0;
}

// Simular el procesamiento de eventos durante una lectura diferida de otra aplicación.
class DelayedText final : public QMimeData {
public:
    explicit DelayedText(std::function<void()> action) : interrupt(std::move(action)) {
        setText("NO");
    }
    mutable bool armed = false;

protected:
    QVariant retrieveData(const QString &format, QMetaType type) const override {
        if (armed && format == "text/plain") {
            armed = false;
            interrupt();
        }
        return QMimeData::retrieveData(format, type);
    }

private:
    std::function<void()> interrupt;
};

static int clipboardFocus(Window &window, Editor *editor, QLineEdit *filter,
                          QAccessibleTextInterface *text, const QString &original) {
    const auto before = window.progress().revision;
    const auto primary = Qt::ControlModifier;
    auto *clipboard = QGuiApplication::clipboard();
    // La revisión, vista y selección siguen siendo válidas cuando el foco
    // cambia al filtro durante la lectura o la confirmación del corte.
    const auto change = QObject::connect(clipboard, &QClipboard::dataChanged,
                                         filter, [filter] { filter->setFocus(); });
    key(editor, Qt::Key_X, primary);
    CHECK(QObject::disconnect(change));
    CHECK(clipboard->text() == "001");
    CHECK(window.progress().revision == before && text->text(0, -1) == original);
    CHECK(window.focusWidget() == filter && text->selectionCount() == 1);
    key(filter, Qt::Key_1, primary);
    CHECK(window.focusWidget() == editor);

    QPointer<DelayedText> source(new DelayedText([filter] { filter->setFocus(); }));
    clipboard->setMimeData(source);
    CHECK(source);
    source->armed = true;
    key(editor, Qt::Key_V, primary);
    CHECK(source && !source->armed);
    CHECK(window.progress().revision == before && text->text(0, -1) == original);
    CHECK(window.focusWidget() == filter && text->selectionCount() == 1);
    key(filter, Qt::Key_1, primary);
    CHECK(window.focusWidget() == editor);

    // El foco puede volver antes de terminar la transferencia.
    source = new DelayedText([&window] {
        QEvent deactivate(QEvent::WindowDeactivate);
        QApplication::sendEvent(&window, &deactivate);
        QEvent activate(QEvent::WindowActivate);
        QApplication::sendEvent(&window, &activate);
    });
    clipboard->setMimeData(source);
    CHECK(source);
    source->armed = true;
    key(editor, Qt::Key_V, primary);
    CHECK(source && !source->armed && window.focusWidget() == editor);
    CHECK(window.progress().revision == before && text->text(0, -1) == original);
    if (QGuiApplication::platformName() == "xcb") {
        source = new DelayedText([filter] { filter->setFocus(); });
        clipboard->setMimeData(source, QClipboard::Selection);
        CHECK(source);
        source->armed = true;
        const QPointF pos(71, 9);
        QMouseEvent middle(QEvent::MouseButtonPress, pos, pos, Qt::MiddleButton, Qt::MiddleButton, {});
        QApplication::sendEvent(editor->viewport(), &middle);
        CHECK(source && !source->armed && window.focusWidget() == filter);
        CHECK(window.progress().revision == before && text->text(0, -1) == original);
        key(filter, Qt::Key_1, primary);
        CHECK(window.focusWidget() == editor);
    }
    CHECK(text->selectionCount() == 1 && text->cursorPosition() == 3);
    return 0;
}

static int shortcutSize(Window &window, QTreeWidget *bindings, QLineEdit *query) {
    auto *expand = window.findChild<QToolButton *>("maximizeKeybindings");
    auto *header = window.findChild<QWidget *>("keybindingHeader");
    auto *dialog = window.findChild<QFrame *>("keyboard");
    CHECK(expand && expand->isVisible() && !expand->isChecked() && header && dialog);
    auto *button = QAccessible::queryAccessibleInterface(expand);
    CHECK(button && button->state().checkable && !button->state().checked);
    CHECK(button->text(QAccessible::Name) == "Maximize Modal Editor");
    const auto normal = dialog->geometry();
    const auto filter = query->text();
    auto *selected = bindings->currentItem();
    CHECK(selected && !filter.isEmpty());
    expand->click();
    QApplication::processEvents();
    CHECK(button->state().checked && button->text(QAccessible::Name) == "Restore Modal Editor");
    CHECK(dialog->geometry() == window.rect().adjusted(8, 35, -8, -35));
    CHECK(query->text() == filter && window.focusWidget() == query && bindings->currentItem() == selected);
    bindings->setFocus();
    const QPointF pos(50, 15);
    QMouseEvent right(QEvent::MouseButtonDblClick, pos, pos, Qt::RightButton, Qt::RightButton, {});
    QApplication::sendEvent(header, &right);
    CHECK(expand->isChecked());
    QMouseEvent left(QEvent::MouseButtonDblClick, pos, pos, Qt::LeftButton, Qt::LeftButton, {});
    QApplication::sendEvent(header, &left);
    QApplication::processEvents();
    CHECK(!button->state().checked && dialog->geometry() == normal);
    CHECK(bindings->currentItem() == selected && window.focusWidget() == bindings);
    key(bindings, Qt::Key_F, Qt::ControlModifier);
    CHECK(window.focusWidget() == query && query->selectedText() == filter);
    return 0;
}

static int bracketKeys() {
    const auto commandShift = Qt::ControlModifier | Qt::ShiftModifier;
    QKeyEvent opening(QEvent::KeyPress, Qt::Key_BraceLeft, commandShift, "{");
    QKeyEvent closing(QEvent::KeyPress, Qt::Key_BraceRight, commandShift, "}");
    QKeyEvent typing(QEvent::KeyPress, Qt::Key_BraceLeft, Qt::ShiftModifier, "{");
    QKeyEvent option(QEvent::KeyPress, Qt::Key_BraceRight, commandShift | Qt::AltModifier);
    CHECK(shortcutKey(opening, QOperatingSystemVersion::MacOS) == Qt::Key_BracketLeft);
    CHECK(shortcutKey(closing, QOperatingSystemVersion::MacOS) == Qt::Key_BracketRight);
    CHECK(shortcutKey(typing, QOperatingSystemVersion::MacOS) == Qt::Key_BraceLeft);
    CHECK(shortcutKey(option, QOperatingSystemVersion::MacOS) == Qt::Key_BraceRight);
    CHECK(shortcutKey(opening, QOperatingSystemVersion::Windows) == Qt::Key_BraceLeft);
    CHECK(opening.text() == "{" && closing.text() == "}");
    return 0;
}

static int hiddenComposition() {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    QFile file(dir.filePath("ime.txt"));
    const auto line = QStringLiteral("foo café 🌍\r\n");
    const auto contents = line.repeated(200);
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(contents.toUtf8()) == contents.toUtf8().size());
    file.close();
    Window window;
    CHECK(window.openFile(file.fileName()));
    window.show();
    QApplication::processEvents();
    auto *editor = window.editorAt(0);
    auto *iface = QAccessible::queryAccessibleInterface(editor);
    CHECK(iface && iface->textInterface());
    auto *text = iface->textInterface();
    auto *bar = editor->verticalScrollBar();
    const auto visible = [&] {
        const auto cursor = editor->inputMethodQuery(Qt::ImCursorRectangle).toRect();
        return !cursor.isEmpty() && editor->viewport()->geometry().contains(cursor);
    };
    const auto clean = window.progress().revision;
    QInputMethodEvent start("日", {}), next("曰", {}), cancel;
    // Componer por encima, por debajo y en una fila parcialmente visible.
    for (int row : {0, 180, 70}) {
        const int offset = row * int(line.size());
        text->setSelection(0, offset, offset + 3);
        editor->restoreScroll({0, 70, 7});
        const int initial = bar->value();
        CHECK(!visible());
        QApplication::sendEvent(editor, &start);
        CHECK(visible() && bar->value() != initial);
        CHECK(editor->scrollPosition().row == 70 && editor->scrollPosition().clipped == 7);
        const int during = bar->value();
        QApplication::sendEvent(editor, &next);
        CHECK(visible() && bar->value() == during);
        QApplication::sendEvent(editor, &cancel);
        CHECK(!editor->composing() && bar->value() == initial);
        CHECK(text->cursorPosition() == offset + 3 && text->selectionCount() == 1);
        CHECK(editor->inputMethodQuery(Qt::ImCurrentSelection).toString() == "foo");
        CHECK(window.progress().revision == clean);
    }
    text->setSelection(0, 3, 0);
    editor->restoreScroll({0, 70, 7});
    QApplication::sendEvent(editor, &start);
    CHECK(visible());
    key(editor, Qt::Key_Escape);
    CHECK(editor->scrollPosition().row == 70 && editor->scrollPosition().clipped == 7);
    QApplication::sendEvent(editor, &start);
    QInputMethodEvent commit;
    commit.setCommitString("曰");
    QApplication::sendEvent(editor, &commit);
    CHECK(visible() && !editor->composing() && editor->scrollPosition().row == 0);
    CHECK(window.progress().revision == clean + 1 && text->text(0, -1) == "曰" + contents.mid(3));
    key(editor, Qt::Key_Z, Qt::ControlModifier);
    CHECK(text->text(0, -1) == contents);
    CHECK(window.close() && file.open(QIODevice::ReadOnly) && file.readAll() == contents.toUtf8());
    return 0;
}

static int closedPicker() {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    QFile file(dir.filePath("café.txt"));
    const auto original = QStringLiteral("東京\r\n").toUtf8();
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(original) == original.size());
    file.close();
    Window window;
    CHECK(window.openFile(file.fileName()));
    window.show();
    QApplication::processEvents();
    auto *editor = window.editorAt(0);
    auto *query = window.findChild<QLineEdit *>("query");
    auto *bindings = window.findChild<QTreeWidget *>("keybindings");
    CHECK(editor && query && bindings);
    const auto primary = Qt::ControlModifier;
    key(editor, Qt::Key_A, {}, "a");
    CHECK(window.windowTitle().contains("●"));
    key(editor, Qt::Key_P, primary);
    CHECK(window.focusWidget() == query);
    key(query, Qt::Key_Escape);
    CHECK(!query->isVisible() && window.focusWidget() == editor);
    // La confirmación pendiente del campo cerrado no puede convertir
    // la segunda tecla de Abrir atajos en un guardado del documento.
    key(editor, Qt::Key_K, primary);
    QInputMethodEvent late;
    late.setCommitString("本");
    QApplication::sendEvent(query, &late);
    key(editor, Qt::Key_S, primary);
    CHECK(file.open(QIODevice::ReadOnly));
    const auto saved = file.readAll();
    if (saved != original)
        std::fprintf(stderr, "archivo de prueba: %s\n", saved.toHex().constData());
    CHECK(saved == original);
    CHECK(!late.isAccepted() && query->text().isEmpty() && bindings->isVisible());
    CHECK(window.focusWidget() == query);
    auto *clipboard = QGuiApplication::clipboard();
    clipboard->setText("BASE");
    bindings->setCurrentItem(bindings->topLevelItem(0));
    CHECK(bindings->currentItem());
    key(bindings, Qt::Key_C, primary);
    CHECK(clipboard->text() == "BASE");
    key(bindings, Qt::Key_Escape);
    CHECK(bindings->isVisible() && window.focusWidget() == query);
    bindings->setFocus();
    key(query, Qt::Key_A, {}, "a");
    CHECK(query->text().isEmpty() && window.focusWidget() == bindings);
    key(bindings, Qt::Key_C, primary);
    CHECK(QJsonDocument::fromJson(clipboard->text().toUtf8()).object().contains("command"));
    key(bindings, Qt::Key_Escape);
    CHECK(!bindings->isVisible() && window.focusWidget() == editor);
    clipboard->setText("BASE");
    key(bindings, Qt::Key_C, primary);
    CHECK(clipboard->text() == "BASE");
    return 0;
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    CHECK(bracketKeys() == 0);
    CHECK(hiddenComposition() == 0);
    CHECK(closedPicker() == 0);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    QFile file(dir.filePath("one.txt"));
    const auto original = QStringLiteral("001 café 🦀\r\né\n");
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(original.toUtf8()) == original.toUtf8().size());
    file.close();
    Window window;
    CHECK(window.openProject(dir.path()));
    CHECK(window.openFile(file.fileName()));
    window.show();
    app.processEvents();
    auto *editor = window.editorAt(0);
    auto *iface = QAccessible::queryAccessibleInterface(editor);
    CHECK(iface && iface->role() == QAccessible::EditableText && iface->state().multiLine);
    auto *text = iface->textInterface();
    CHECK(text && text->characterCount() == original.size() && text->text(0, -1) == original);
    CHECK(!text->characterRect(0).isEmpty());
    CHECK(text->offsetAtPoint(text->characterRect(0).topLeft()) == 0);
    const auto primary = Qt::ControlModifier;
    const auto initial = window.progress().revision;
    if (app.platformName() == "offscreen" || app.platformName() == "xcb") {
        QPointer<DelayedText> source(new DelayedText([text] { text->setSelection(0, 0, 3); }));
        app.clipboard()->setMimeData(source);
        CHECK(source);
        source->armed = true;
        key(editor, Qt::Key_V, primary);
        CHECK(source && !source->armed);
        CHECK(window.progress().revision == initial && text->text(0, -1) == original);
        CHECK(text->selectionCount() == 1 && text->cursorPosition() == 3);
        text->setCursorPosition(0);
    }
    key(editor, Qt::Key_C, primary);
    // Algunos portapapeles nativos normalizan CRLF a LF.
    CHECK(app.clipboard()->text().replace("\r\n", "\n") == QStringLiteral("001 café 🦀\n"));
    CHECK(text->selectionCount() == 0 && text->cursorPosition() == 0);
    app.clipboard()->setText("BASE");
    key(editor, Qt::Key_X, primary);
    CHECK(window.progress().revision == initial + 1 && text->text(0, -1) == QStringLiteral("é\n"));
    key(editor, Qt::Key_V, primary);
    CHECK(text->text(0, -1) == original);
    key(editor, Qt::Key_Z, primary);
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->selectionCount() == 0);
#ifndef Q_OS_MACOS
    text->setCursorPosition(0);
    app.clipboard()->setText("BASE");
    key(editor, Qt::Key_Delete, Qt::ShiftModifier);
    CHECK(app.clipboard()->text().replace("\r\n", "\n") == QStringLiteral("001 café 🦀\n"));
    CHECK(text->text(0, -1) == QStringLiteral("é\n"));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->selectionCount() == 0);
    text->setSelection(0, 0, 3);
    key(editor, Qt::Key_Delete, Qt::ShiftModifier);
    CHECK(app.clipboard()->text() == "001" && text->text(0, -1) == original.mid(3));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->selectionCount() == 1);
    text->setCursorPosition(0);
#endif
#ifdef Q_OS_MACOS
    const auto word = Qt::AltModifier;
#else
    const auto word = Qt::ControlModifier;
#endif
    text->setCursorPosition(8);
    key(editor, Qt::Key_Left, word | Qt::ShiftModifier);
    CHECK(text->selectionCount() == 1 && text->cursorPosition() == 4);
    key(editor, Qt::Key_Backspace, word);
    CHECK(text->text(0, -1) == QStringLiteral("001  🦀\r\né\n"));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->selectionCount() == 1);
    text->setCursorPosition(0);
    key(editor, Qt::Key_Delete, word);
    CHECK(text->text(0, -1) == original.mid(3));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->cursorPosition() == 0);
    key(editor, Qt::Key_Right, word);
    CHECK(text->cursorPosition() == 3);
    key(editor, Qt::Key_Backspace, word);
    CHECK(text->text(0, -1) == original.mid(3));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->cursorPosition() == 3);
    text->setSelection(0, 0, 3);
#ifdef Q_OS_MACOS
    key(editor, Qt::Key_2, Qt::AltModifier, "@");
#else
    key(editor, Qt::Key_2, Qt::AltModifier, "2");
    key(editor, Qt::Key_2, primary | Qt::AltModifier, "2");
    CHECK(text->text(0, -1) == original && text->selectionCount() == 1);
    key(editor, Qt::Key_2, Qt::GroupSwitchModifier, "@");
#endif
    CHECK(text->text(0, -1) == "@" + original.mid(3));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original);
    app.clipboard()->setText("BASE");
    // En una plataforma sin PRIMARY el botón central nunca pega CLIPBOARD.
    // La prueba X11 usa una selección distinta y un clic en la columna cero.
    const bool x11 = app.platformName() == "xcb";
    if (x11 || !app.clipboard()->supportsSelection()) {
        if (x11) {
            CHECK(app.clipboard()->supportsSelection());
            text->setCursorPosition(0);
            CHECK(text->selectionCount() == 0);
            QPointer<DelayedText> source(new DelayedText([text] { text->setSelection(0, 0, 3); }));
            app.clipboard()->setMimeData(source, QClipboard::Selection);
            CHECK(source);
            source->armed = true;
            const QPointF pos(71, 9);
            QMouseEvent middle(QEvent::MouseButtonPress, pos, pos, Qt::MiddleButton, Qt::MiddleButton, {});
            QApplication::sendEvent(editor->viewport(), &middle);
            CHECK(source && !source->armed);
            CHECK(text->text(0, -1) == original && text->cursorPosition() == 3);
            app.clipboard()->setText("東京", QClipboard::Selection);
        }
        text->setSelection(0, 0, 3);
        const QPointF start(71, 9);
        QMouseEvent click(QEvent::MouseButtonPress, start, start, Qt::MiddleButton, Qt::MiddleButton, {});
        QApplication::sendEvent(editor->viewport(), &click);
        app.processEvents();
        CHECK(app.clipboard()->text() == "BASE");
        if (x11) {
            CHECK(text->text(0, -1) == "東京" + original);
            key(editor, Qt::Key_Z, primary);
        }
        CHECK(text->text(0, -1) == original);
    }
    text->setSelection(0, 0, 3);
    CHECK(text->selectionCount() == 1 && text->cursorPosition() == 3);
    const auto before = window.progress().revision;
    QKeyEvent overrideKey(QEvent::ShortcutOverride, Qt::Key_X, primary | Qt::ShiftModifier);
    overrideKey.ignore();
    QApplication::sendEvent(editor, &overrideKey);
    CHECK(overrideKey.isAccepted() && window.progress().revision == before);
    key(editor, Qt::Key_X, primary | Qt::ShiftModifier);
    auto *filter = window.findChild<QLineEdit *>("extensions");
    CHECK(filter && filter->isVisible() && window.focusWidget() == filter);
    CHECK(text->selectionCount() == 1 && app.clipboard()->text() == "BASE");
    CHECK(lateInput(window, editor, filter, text, original) == 0);
    key(filter, Qt::Key_1, primary);
    CHECK(window.focusWidget() == editor && text->selectionCount() == 1);
    // P06. La segunda tecla pertenece a la secuencia fallida. No puede
    // caer en la edición de texto ni en los atajos nativos de Qt.
    for (int code : {Qt::Key_A, Qt::Key_X, Qt::Key_V, Qt::Key_Escape}) {
        key(editor, Qt::Key_K, primary);
        CHECK(!window.statusBar()->currentMessage().isEmpty());
        const bool plain = code == Qt::Key_A || code == Qt::Key_Escape;
        key(editor, code, plain ? Qt::NoModifier : primary, code == Qt::Key_A ? "a" : "");
        CHECK(window.statusBar()->currentMessage().isEmpty());
        CHECK(window.progress().revision == before && text->text(0, -1) == original);
        CHECK(editor->inputMethodQuery(Qt::ImCurrentSelection).toString() == "001");
        CHECK(window.focusWidget() == editor && app.clipboard()->text() == "BASE");
    }
    if (app.platformName() == "offscreen" || x11)
        CHECK(clipboardFocus(window, editor, filter, text, original) == 0);
    key(editor, Qt::Key_X, primary);
    CHECK(app.clipboard()->text() == "001" && window.progress().revision == before + 1);
    CHECK(text->text(0, -1) == original.mid(3));
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original && text->selectionCount() == 1);
    key(editor, Qt::Key_K, primary);
    key(editor, Qt::Key_S, primary);
    auto *query = window.findChild<QLineEdit *>("query");
    CHECK(query && query->isVisible() && window.focusWidget() == query);
    for (const auto *title : {"Explorer", "Extensions", "Keyboard Shortcuts"}) {
        bool found = false;
        for (auto *label : window.findChildren<QLabel *>()) {
            if (label->text() != title)
                continue;
            CHECK(label->textFormat() == Qt::PlainText);
            auto *info = QAccessible::queryAccessibleInterface(label);
            CHECK(info && info->role() == QAccessible::StaticText);
            CHECK(info->text(QAccessible::Name) == title);
            found = true;
        }
        CHECK(found);
    }
    auto *bindings = window.findChild<QTreeWidget *>("keybindings");
    CHECK(bindings && bindings->isVisible() && bindings->topLevelItemCount() > 1);
    app.processEvents();
    const int keysLeft = bindings->columnViewportPosition(1);
    const int sourceLeft = bindings->columnViewportPosition(3);
    auto *record = window.findChild<QToolButton *>("recordKeys");
    CHECK(record && record->isVisible() && !record->isChecked());
    auto *order = window.findChild<QToolButton *>("sortByPrecedence");
    auto *clearQuery = window.findChild<QToolButton *>("clearKeybindingsFilter");
    CHECK(order && order->isVisible() && !order->isChecked());
    CHECK(clearQuery && clearQuery->isVisible() && !clearQuery->isEnabled());
    key(query, Qt::Key_unknown, {}, "toggle panel");
    CHECK(bindings->topLevelItemCount() == 3 && clearQuery->isEnabled());
    CHECK(bindings->topLevelItem(0)->text(0) == "View: Toggle Maximized Panel");
    order->setChecked(true); // La acción accesible Toggle no requiere un clic.
    CHECK(order->isChecked() && query->selectedText() == "toggle panel");
    CHECK(bindings->topLevelItem(0)->text(0) == "View: Toggle Panel Visibility");
    CHECK(bindings->topLevelItem(1)->text(0) == "View: Toggle Secondary Side Bar Visibility");
    CHECK(bindings->topLevelItem(2)->text(0) == "View: Toggle Maximized Panel");
    clearQuery->click();
    CHECK(query->text().isEmpty() && !clearQuery->isEnabled() && order->isChecked());
    CHECK(window.focusWidget() == query && bindings->topLevelItemCount() > 2);
    key(query, Qt::Key_unknown, {}, "toggle panel");
    key(query, Qt::Key_P, Qt::AltModifier);
    CHECK(!order->isChecked() && query->selectedText() == "toggle panel");
    CHECK(bindings->topLevelItem(0)->text(0) == "View: Toggle Maximized Panel");
    bindings->setFocus();
    bindings->setCurrentItem(bindings->topLevelItem(1));
    clearQuery->click();
    CHECK(window.focusWidget() == bindings);
    CHECK(bindings->currentItem() == bindings->topLevelItem(0));
    CHECK(query->text().isEmpty());
    key(bindings, Qt::Key_F, primary);
    CHECK(window.focusWidget() == query);
    record->click();
    key(query, Qt::Key_P, Qt::AltModifier);
    CHECK(!order->isChecked() && query->text() == "\"alt+p\"");
    clearQuery->click();
    CHECK(record->isChecked() && query->text().isEmpty());
    record->click();
    const auto revision = window.progress().revision;
    const auto primaryName = QOperatingSystemVersion::currentType() == QOperatingSystemVersion::MacOS
        ? QStringLiteral("cmd") : QStringLiteral("ctrl");
    key(query, Qt::Key_K, Qt::AltModifier);
    CHECK(record->isChecked() && query->isReadOnly() && window.focusWidget() == query);
    auto *control = QAccessible::queryAccessibleInterface(record);
    CHECK(control && control->state().checked && control->text(QAccessible::Name) == "Record Keys");
    key(query, Qt::Key_Control, primary);
    CHECK(query->text().isEmpty());
#ifdef Q_OS_MACOS
    key(query, Qt::Key_BraceLeft, primary | Qt::ShiftModifier, "{");
    CHECK(query->text() == "\"cmd+shift+[\"" && bindings->topLevelItemCount() == 1);
    CHECK(bindings->topLevelItem(0)->text(0) == "View: Open Previous Editor");
    clearQuery->click();
    key(query, Qt::Key_BracketRight, primary | Qt::ShiftModifier, "}");
    CHECK(query->text() == "\"cmd+shift+]\"" && bindings->topLevelItemCount() == 1);
    CHECK(bindings->topLevelItem(0)->text(0) == "View: Open Next Editor");
    clearQuery->click();
#endif
    key(query, Qt::Key_Return, primary, "\r");
    CHECK(query->text() == "\"" + primaryName + "+enter\"" && bindings->topLevelItemCount() == 1);
    CHECK(bindings->topLevelItem(0)->text(0) == "Insert Line Below");
    clearQuery->click();
    key(query, Qt::Key_Enter, primary | Qt::ShiftModifier | Qt::KeypadModifier, "\r");
    CHECK(query->text() == "\"" + primaryName + "+shift+enter\"" && bindings->topLevelItemCount() == 1);
    CHECK(bindings->topLevelItem(0)->text(0) == "Insert Line Above");
    CHECK(window.progress().revision == revision && record->isChecked());
    clearQuery->click();
    key(query, Qt::Key_K, primary);
    CHECK(query->text() == "\"" + primaryName + "+k\"" && bindings->topLevelItemCount() == 3);
#ifdef Q_OS_MACOS
    key(query, Qt::Key_Right, primary | Qt::AltModifier);
#else
    key(query, Qt::Key_PageDown, primary);
#endif
    CHECK(bindings->topLevelItemCount() == 1);
    CHECK(bindings->topLevelItem(0)->text(0) == "View: Open Next Editor in Group");
    clearQuery->click();
    key(query, Qt::Key_K, primary);
    QKeyEvent repeated(QEvent::KeyPress, Qt::Key_K, primary, {}, true);
    QApplication::sendEvent(query, &repeated);
    key(query, Qt::Key_S, primary);
    CHECK(query->text() == "\"" + primaryName + "+k " + primaryName + "+s\"");
    CHECK(bindings->topLevelItemCount() == 1);
    CHECK(bindings->topLevelItem(0)->text(0) == "Preferences: Open Keyboard Shortcuts");
    CHECK(bindings->topLevelItem(0)->data(1, Qt::UserRole).toInt() == 2);
    QKeyEvent closing(QEvent::ShortcutOverride, Qt::Key_W, primary);
    closing.ignore();
    QApplication::sendEvent(query, &closing);
    CHECK(closing.isAccepted());
    key(query, Qt::Key_W, primary);
    CHECK(query->text() == "\"" + primaryName + "+w\"" && bindings->topLevelItemCount() == 1);
    record->click();
    CHECK(!record->isChecked() && !query->isReadOnly() && query->hasSelectedText());
    record->click();
    key(query, Qt::Key_F12);
    CHECK(query->text() == "\"f12\"" && bindings->topLevelItemCount() == 1);
    key(query, Qt::Key_Escape);
    CHECK(!record->isVisible() && !record->isChecked() && !query->isReadOnly());
    CHECK(window.focusWidget() == editor && text->selectionCount() == 1);
    CHECK(window.progress().revision == revision && text->text(0, -1) == original);
    key(editor, Qt::Key_K, primary);
    key(editor, Qt::Key_S, primary);
    CHECK(query->text().isEmpty() && !record->isChecked());
    key(query, Qt::Key_unknown, {}, "@command:workbench.action.files.save");
    CHECK(bindings->topLevelItemCount() == 1);
    auto *save = bindings->topLevelItem(0);
    CHECK(save->text(0) == "File: Save" && save->text(2) == "editorTextFocus");
    auto *accessible = QAccessible::queryAccessibleInterface(bindings);
    CHECK(accessible && accessible->tableInterface());
    auto *cell = accessible->tableInterface()->cellAt(0, 1);
    CHECK(cell && cell->text(QAccessible::Name) == save->text(1) && !save->text(1).isEmpty());
    key(query, Qt::Key_Down);
    CHECK(bindings->currentItem() == save);
    app.processEvents();
    CHECK(bindings->columnViewportPosition(1) == keysLeft);
    CHECK(bindings->columnViewportPosition(3) == sourceLeft);
    CHECK(shortcutSize(window, bindings, query) == 0);
    window.resize(820, 600);
    app.processEvents();
    CHECK(bindings->currentItem() == save && window.focusWidget() == query);
    key(query, Qt::Key_Return);
    CHECK(query->isVisible() && text->text(0, -1) == original);
    query->selectAll();
    key(query, Qt::Key_unknown, {}, "searchInputFocus");
    QStringList expectedSearchKeys = {
        "Find", "Search: Find in Files", "View: Focus into Primary Side Bar", "View: Show Explorer", "View: Toggle Primary Side Bar Visibility",
        "View: Toggle Secondary Side Bar Visibility"
    };
#ifndef Q_OS_WIN
    expectedSearchKeys.prepend("Exit");
#endif
    CHECK(bindings->topLevelItemCount() == expectedSearchKeys.size());
    for (int i = 0; i < bindings->topLevelItemCount(); ++i)
        CHECK(bindings->topLevelItem(i)->text(0) == expectedSearchKeys.at(i));
    key(query, Qt::Key_Up);
    CHECK(bindings->currentItem() == bindings->topLevelItem(bindings->topLevelItemCount() - 1));
    window.resize(1280, 800);
    app.processEvents();
    query->selectAll();
    key(query, Qt::Key_Z, {}, "z");
    CHECK(bindings->topLevelItemCount() > 0);
    // Ocultar el filtro con el foco dentro puede activar otro control de la ventana.
    bool diverted = false;
    const auto focus = QObject::connect(&app, &QApplication::focusChanged,
        [&](QWidget *, QWidget *next) {
            if (next && next != editor)
                diverted = true;
        });
    key(query, Qt::Key_W, primary);
    QObject::disconnect(focus);
    CHECK(!query->isVisible() && window.focusWidget() == editor);
    CHECK(!diverted);
    // Inspeccionar un comando desde la paleta nunca debe ejecutarlo.
    auto *shortcut = window.findChild<QToolButton *>("shortcut");
    CHECK(shortcut && !shortcut->isVisible());
    const auto beforeShortcut = window.progress().revision;
    key(editor, Qt::Key_F1);
    CHECK(query->isVisible() && shortcut->isVisible());
    CHECK(!record->isVisible() && !order->isVisible() && !clearQuery->isVisible());
    key(query, Qt::Key_unknown, {}, "Toggle Primary Side Bar Visibility");
    CHECK(shortcut->accessibleName().contains("Toggle Primary Side Bar Visibility"));
    auto *button = QAccessible::queryAccessibleInterface(shortcut);
    CHECK(button && button->actionInterface());
    button->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    QElapsedTimer timer;
    timer.start();
    while (!bindings->isVisible() && timer.elapsed() < 1500)
        app.processEvents();
    CHECK(!shortcut->isVisible() && bindings->isVisible() && bindings->topLevelItemCount() == 1);
    CHECK(query->text() == "@command:workbench.action.toggleSidebarVisibility");
    CHECK(window.focusWidget() == bindings);
    CHECK(bindings->currentItem() == bindings->topLevelItem(0));
    key(bindings, Qt::Key_C, primary);
    const auto copy = QJsonDocument::fromJson(app.clipboard()->text().toUtf8()).object();
    CHECK(copy.value("command").toString() == "workbench.action.toggleSidebarVisibility");
    CHECK(copy.value("when").toString() == bindings->currentItem()->text(2));
    CHECK(copy.value("key").toString() == (QOperatingSystemVersion::currentType() ==
          QOperatingSystemVersion::MacOS ? "cmd+b" : "ctrl+b"));
    key(bindings, Qt::Key_F, primary);
    CHECK(query->hasSelectedText() && window.focusWidget() == query);
    key(query, Qt::Key_Escape);
    CHECK(!query->isVisible() && window.focusWidget() == editor);
    key(editor, Qt::Key_F1);
    auto *options = window.findChild<QListWidget *>("options");
    auto *hovered = window.findChild<QToolButton *>("hoveredShortcut");
    CHECK(options && hovered);
    key(query, Qt::Key_unknown, {}, "Toggle Primary Side Bar Visibility");
    CHECK(options->count() >= 4);
    options->itemEntered(options->item(options->count() - 1));
    CHECK(hovered->isVisible() && hovered->accessibleName().contains("Focus into Primary Side Bar"));
    CHECK(options->currentRow() == 0 && window.focusWidget() == query);
    hovered->click();
    CHECK(bindings->isVisible() && query->text() == "@command:workbench.action.focusSideBar");
    key(bindings, Qt::Key_W, primary);
    CHECK(window.focusWidget() == editor);
    key(editor, Qt::Key_F1);
    options->itemEntered(options->item(1));
    CHECK(hovered->isVisible());
    hovered->setDown(true);
    shortcut->setDown(true);
    key(query, Qt::Key_unknown, {}, "Toggle Maximized Panel");
    CHECK(!shortcut->isDown() && !hovered->isDown() && shortcut->isVisible());
    shortcut->click();
    CHECK(query->text() == "@command:workbench.action.toggleMaximizedPanel");
    CHECK(bindings->currentItem() && bindings->currentItem()->text(1).isEmpty());
    key(bindings, Qt::Key_W, primary);
    CHECK(window.focusWidget() == editor && window.progress().revision == beforeShortcut);
    CHECK(text->text(0, -1) == original && text->selectionCount() == 1);
    const auto clean = window.progress().revision;
    key(editor, Qt::Key_K, primary);
    const auto inputBox = [editor] {
        return editor->inputMethodQuery(Qt::ImCursorRectangle).toRect();
    };
    CHECK(editor->inputMethodQuery(Qt::ImAnchorPosition).toInt() == 0);
    CHECK(editor->inputMethodQuery(Qt::ImCursorPosition).toInt() == 3);
    const auto selectedBox = inputBox();
    QInputMethodEvent preedit("かな", {});
    QApplication::sendEvent(editor, &preedit);
    const auto previewBox = inputBox();
    CHECK(!previewBox.isEmpty() && !editor->grab().isNull());
    CHECK(text->text(0, -1) == original);
    CHECK(editor->inputMethodQuery(Qt::ImCurrentSelection).toString() == "001");
    QKeyEvent quitOverride(QEvent::ShortcutOverride, Qt::Key_Q, primary);
    quitOverride.ignore();
    QApplication::sendEvent(editor, &quitOverride);
    CHECK(quitOverride.isAccepted());
    key(editor, Qt::Key_Q, primary);
    CHECK(window.isVisible() && editor->composing());
    key(editor, Qt::Key_X, primary);
    key(editor, Qt::Key_Return);
    CHECK(window.progress().revision == clean && text->selectionCount() == 1);
    QInputMethodEvent cancel;
    QApplication::sendEvent(editor, &cancel);
    CHECK(text->text(0, -1) == original && window.progress().revision == clean);
    CHECK(inputBox() == selectedBox);
    // Con selección invertida la composición debe ocupar el mismo lugar.
    text->setSelection(0, 3, 0);
    CHECK(text->cursorPosition() == 0);
    CHECK(editor->inputMethodQuery(Qt::ImAnchorPosition).toInt() == 3);
    CHECK(editor->inputMethodQuery(Qt::ImCursorPosition).toInt() == 0);
    QApplication::sendEvent(editor, &preedit);
    CHECK(inputBox() == previewBox);
    QApplication::sendEvent(editor, &cancel);
    CHECK(text->cursorPosition() == 0 && text->selectionCount() == 1);
    text->setSelection(0, 0, 3);
    key(editor, Qt::Key_S, primary);
    CHECK(!query->isVisible());
    QApplication::sendEvent(editor, &preedit);
    QInputMethodEvent converted("仮名", {});
    QApplication::sendEvent(editor, &converted);
    const auto convertedBox = inputBox();
    CHECK(window.progress().revision == clean && text->selectionCount() == 1);
    QInputMethodEvent commit;
    commit.setCommitString("仮名");
    QApplication::sendEvent(editor, &commit);
    CHECK(window.progress().revision == clean + 1 && text->text(0, -1) == "仮名" + original.mid(3));
    CHECK(inputBox().topLeft() == convertedBox.topLeft());
    CHECK(inputBox().height() == convertedBox.height());
    CHECK(convertedBox.width() == 1 && inputBox().width() == 2);
    CHECK(editor->inputMethodQuery(Qt::ImCursorPosition).toInt() == 2);
    CHECK(editor->inputMethodQuery(Qt::ImSurroundingText).toString() == "仮名 café 🦀");
    QInputMethodEvent amend;
    amend.setCommitString("字", -1, 1);
    QApplication::sendEvent(editor, &amend);
    CHECK(text->text(0, 2) == "仮字");
    CHECK(editor->inputMethodQuery(Qt::ImSurroundingText).toString() == "仮字 café 🦀");
    key(editor, Qt::Key_Z, primary);
    key(editor, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original);
    key(editor, Qt::Key_C, primary);
    CHECK(app.clipboard()->text() == "001");
    app.clipboard()->setText("🦀");
    key(editor, Qt::Key_V, primary);
    CHECK(text->text(0, 2) == "🦀");
    key(editor, Qt::Key_Z, primary);
    key(editor, Qt::Key_P, primary);
    CHECK(query->isVisible());
    key(query, Qt::Key_Escape);
    CHECK(!query->isVisible() && window.focusWidget() == editor);
    key(editor, Qt::Key_F1);
    CHECK(query->isVisible());
    CHECK(options && options->isVisible() && !bindings->isVisible());
    CHECK(options->y() < 60 && options->height() > query->parentWidget()->height() / 2);
    key(query, Qt::Key_Escape);
    key(editor, Qt::Key_Backslash, primary);
    auto *other = QAccessible::queryAccessibleInterface(window.editorAt(1));
    CHECK(other && other->textInterface() && other->editableTextInterface());
    CHECK(other->text(QAccessible::Name) != iface->text(QAccessible::Name));
    other->textInterface()->setCursorPosition(4);
    CHECK(text->cursorPosition() == 3 && other->textInterface()->cursorPosition() == 4);
    other->editableTextInterface()->replaceText(0, 3, "🦀");
    CHECK(text->text(0, 2) == "🦀");
    other->editableTextInterface()->deleteText(0, 1);
    CHECK(text->text(0, 2) == "🦀");
    key(window.editorAt(1), Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original);
    const auto longLine = QStringLiteral("東京🌍").repeated(800);
    other->editableTextInterface()->insertText(0, longLine);
    auto *right = window.editorAt(1);
    const auto context = right->inputMethodQuery(Qt::ImSurroundingText).toString();
    const auto cursor = right->inputMethodQuery(Qt::ImCursorPosition).toInt();
    CHECK(context.toUtf8().size() <= 4000 && !context.contains(QChar::ReplacementCharacter));
    CHECK(cursor > 0 && cursor < context.size() && context.mid(cursor) == "001 café 🦀");
    CHECK(right->inputMethodQuery(Qt::ImAbsolutePosition).toInt() == longLine.size());
    CHECK(right->inputMethodQuery(Qt::ImAnchorPosition).toInt() == cursor);
    // El comienzo de la selección queda fuera de la vista. Componer allí
    // desplaza la línea. Cancelar recupera la posición y la selección.
    other->textInterface()->setSelection(0, 0, int(longLine.size()));
    const int initialLeft = right->horizontalScrollBar()->value();
    CHECK(initialLeft > 0);
    QApplication::sendEvent(right, &preedit);
    const auto box = right->inputMethodQuery(Qt::ImCursorRectangle).toRect();
    CHECK(right->horizontalScrollBar()->value() < initialLeft);
    CHECK(!box.isEmpty() && right->viewport()->rect().contains(right->viewport()->mapFrom(right, box.topLeft())));
    key(right, Qt::Key_Escape);
    CHECK(!right->composing() && right->horizontalScrollBar()->value() == initialLeft);
    CHECK(right->inputMethodQuery(Qt::ImCurrentSelection).toString() == longLine);
    QApplication::sendEvent(right, &converted);
    QApplication::sendEvent(right, &commit);
    CHECK(!right->composing() && text->text(0, -1) == "仮名" + original);
    key(right, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == longLine + original);
    key(right, Qt::Key_Z, primary);
    CHECK(text->text(0, -1) == original);
    CHECK(right->inputMethodQuery(Qt::ImSurroundingText).toString() == "001 café 🦀");
    CHECK(window.close());
    CHECK(file.open(QIODevice::ReadOnly) && file.readAll() == original.toUtf8());
    return 0;
}
