#include "editor.h"
#include "file_rows.h"
#include "window.h"
#include <QApplication>
#include <QAccessible>
#include <QDir>
#include <QFile>
#include <QKeyEvent>
#include <QElapsedTimer>
#include <QThread>
#include <QTimer>
#include <QMessageBox>
#include <QListView>
#include <QListWidget>
#include <QMouseEvent>
#include <QLineEdit>
#include <QMenuBar>
#include <QPushButton>
#include <QToolButton>
#include <QShortcut>
#include <QScrollBar>
#include <QSettings>
#include <QSplitter>
#include <QStatusBar>
#include <QTabBar>
#include <QTemporaryDir>
#include <QWindow>
#include <algorithm>
#include <cstdio>
#include <utility>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
void key(Window &window, int code, Qt::KeyboardModifiers mods = {}, QEvent::Type type = QEvent::KeyPress) {
    QKeyEvent event(type, code, mods);
    QApplication::sendEvent(window.focusWidget(), &event);
    QApplication::processEvents();
}

void click(QWidget *widget, QPoint pos, bool twice = false) {
    auto send = [=](QEvent::Type type) {
        auto buttons = type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton;
        QMouseEvent mouse(type, pos, widget->mapToGlobal(pos), Qt::LeftButton, buttons, {});
        QApplication::sendEvent(widget, &mouse);
    };
    send(QEvent::MouseButtonPress);
    send(QEvent::MouseButtonRelease);
    if (twice) {
        send(QEvent::MouseButtonDblClick);
        send(QEvent::MouseButtonRelease);
    }
    QApplication::processEvents();
}

int recentActions(Window &window, QListWidget *recent, QTabBar *tabs,
                  const QPersistentModelIndex &original, Qt::KeyboardModifiers ctrl, int release) {
    auto closeId = [recent](const char *name) -> QAccessible::Id {
        auto *button = recent->findChild<QToolButton *>(name);
        if (!button || !button->isVisible() || !button->isEnabled())
            return 0;
        return QAccessible::uniqueId(QAccessible::queryAccessibleInterface(button));
    };
    auto retired = [](QAccessible::Id id) {
        auto *old = QAccessible::accessibleInterface(id);
        if (!old)
            return true;
        const bool disabled = old->state().disabled;
        if (auto *action = old->actionInterface())
            action->doAction(QAccessibleActionInterface::pressAction());
        return disabled;
    };
    // El lector puede solicitar el cierre anterior después de avanzar con Control pulsado.
    const auto firstClose = closeId("closeRecent");
    CHECK(firstClose);
    for (int row : {2, 0}) {
        key(window, Qt::Key_Down, ctrl);
        const bool disabled = retired(firstClose);
        QApplication::sendPostedEvents(nullptr, QEvent::MetaCall);
        CHECK(tabs->count() == 3);
        CHECK(disabled);
        CHECK(closeId("closeRecent") && closeId("closeRecent") != firstClose);
        CHECK(original.isValid() && original.row() == 1);
        CHECK(recent->currentRow() == row && tabs->currentIndex() == 2);
    }
    for (int row : {2, 1}) {
        key(window, Qt::Key_Up, ctrl);
        CHECK(recent->currentRow() == row && tabs->currentIndex() == 2);
    }
    recent->itemEntered(recent->item(0));
    const auto hoverClose = closeId("closeHovered");
    CHECK(hoverClose);
    recent->itemEntered(recent->item(2));
    CHECK(retired(hoverClose) && closeId("closeHovered") != hoverClose);
    auto buttons = [recent] {
        return recent->viewport()->findChildren<QToolButton *>(QString(), Qt::FindDirectChildrenOnly);
    };
    // Simular una ráfaga sin dar tiempo al lector a consumir los eventos.
    for (int n = 0; n < 48; ++n)
        recent->itemEntered(recent->item(n % 2 ? 2 : 0));
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(buttons().size() <= 34);
    for (auto *button : buttons())
        CHECK(button->isEnabled() == button->isVisible());
    const auto lastClose = closeId("closeRecent");
    const auto lastHover = closeId("closeHovered");
    CHECK(lastClose && lastHover);
    key(window, release, {}, QEvent::KeyRelease);
    CHECK(retired(lastClose) && retired(lastHover) && tabs->count() == 3);
    CHECK(!recent->isVisible() && tabs->currentIndex() == 1);
    QElapsedTimer idle;
    idle.start();
    while (!buttons().isEmpty() && idle.elapsed() < 3000) {
        QApplication::processEvents();
        QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
        QThread::msleep(10);
    }
    CHECK(buttons().isEmpty());
    CHECK(window.editorAt(0)->scrollPosition().row == 90);
    CHECK(window.editorAt(0)->scrollPosition().clipped == 7);
    CHECK(window.editorAt(0)->horizontalScrollBar()->value() == 50);
    key(window, Qt::Key_Tab, ctrl);
    const auto cancelled = closeId("closeRecent");
    key(window, Qt::Key_Escape, ctrl);
    CHECK(cancelled && retired(cancelled) && tabs->count() == 3);
    key(window, release, {}, QEvent::KeyRelease);
    CHECK(!recent->isVisible() && tabs->currentIndex() == 1);
    key(window, Qt::Key_Tab, ctrl);
    QEvent deactivate(QEvent::WindowDeactivate);
    QApplication::sendEvent(&window, &deactivate);
    key(window, release, {}, QEvent::KeyRelease);
    CHECK(!recent->isVisible() && tabs->currentIndex() == 1);
    return 0;
}

int quickRecent() {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    Window window;
    for (auto name : {"a.txt", "b.txt", "c.txt"}) {
        QFile file(dir.filePath(name));
        CHECK(file.open(QIODevice::WriteOnly));
        file.close();
        CHECK(window.openFile(file.fileName()));
    }
    window.show();
    QApplication::processEvents();
    auto *query = window.findChild<QLineEdit *>("query");
    auto *rows = window.findChild<QListWidget *>("options");
    CHECK(query && rows);
    auto send = [&](int code, QEvent::Type type, Qt::KeyboardModifiers mods = {}) {
        QKeyEvent event(type, code, mods);
        QApplication::sendEvent(query, &event);
        QApplication::processEvents();
    };
    const auto primary = Qt::ControlModifier;
    key(window, Qt::Key_P, primary);
    send(Qt::Key_Control, QEvent::KeyRelease);
    CHECK(query->isVisible() && rows->count() == 3 && rows->currentRow() == 0);
    send(Qt::Key_P, QEvent::KeyPress, primary);
    CHECK(rows->currentRow() == 1 && window.windowTitle().startsWith("c.txt"));
    send(Qt::Key_P, QEvent::KeyPress, primary);
    CHECK(rows->currentRow() == 2 && query->text().isEmpty());
    send(Qt::Key_Control, QEvent::KeyRelease);
    CHECK(!query->isVisible() && window.windowTitle().startsWith("a.txt"));
    key(window, Qt::Key_P, primary);
    send(Qt::Key_P, QEvent::KeyPress, primary);
    send(Qt::Key_Escape, QEvent::KeyPress);
    send(Qt::Key_Control, QEvent::KeyRelease);
    CHECK(!query->isVisible() && window.windowTitle().startsWith("a.txt"));
    key(window, Qt::Key_P, primary);
    send(Qt::Key_P, QEvent::KeyPress, primary);
    query->insert("b.txt");
    send(Qt::Key_Control, QEvent::KeyRelease);
    CHECK(query->isVisible() && rows->count() == 1);
    send(Qt::Key_Escape, QEvent::KeyPress);
    key(window, Qt::Key_P, primary);
    auto *forget = [&]() -> QToolButton * {
        for (auto *button : window.findChildren<QToolButton *>())
            if (button->isVisible() && button->accessibleName().startsWith("Remove ")
                && button->accessibleName().contains("a.txt"))
                return button;
        return nullptr;
    }();
    CHECK(forget && forget->toolTip().contains("Recently Opened"));
    // Un clic que termina después de escribir no puede quitar otra ruta.
    const auto center = forget->rect().center();
    QMouseEvent press(QEvent::MouseButtonPress, center, forget->mapToGlobal(center),
                      Qt::LeftButton, Qt::LeftButton, {});
    QApplication::sendEvent(forget, &press);
    CHECK(forget->isDown());
    query->insert("b.txt");
    CHECK(!forget->isDown() && !forget->isVisible());
    query->clear();
    send(Qt::Key_Escape, QEvent::KeyPress);
    key(window, Qt::Key_P, primary);
    QMouseEvent release(QEvent::MouseButtonRelease, center, forget->mapToGlobal(center),
                        Qt::LeftButton, Qt::NoButton, {});
    QApplication::sendEvent(forget, &release);
    CHECK(rows->count() == 3 && forget->isVisible());
    send(Qt::Key_P, QEvent::KeyPress, primary);
    CHECK(forget->accessibleName().contains("c.txt"));
    auto *button = QAccessible::queryAccessibleInterface(forget);
    CHECK(button && button->actionInterface());
    button->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    QElapsedTimer timer;
    timer.start();
    while (rows->count() == 3 && timer.elapsed() < 2000) {
        QApplication::processEvents();
        QThread::msleep(10);
    }
    CHECK(rows->count() == 2 && rows->currentRow() == -1);
    send(Qt::Key_Control, QEvent::KeyRelease);
    send(Qt::Key_Return, QEvent::KeyPress);
    CHECK(window.focusWidget() == query && window.windowTitle().startsWith("a.txt"));
    for (int remaining : {1, 0}) {
        send(Qt::Key_Down, QEvent::KeyPress);
        CHECK(forget->isVisible());
        forget->click();
        CHECK(rows->count() == remaining && rows->currentRow() == -1);
    }
    CHECK(!forget->isVisible() && query->isVisible());
    send(Qt::Key_Escape, QEvent::KeyPress);
    key(window, Qt::Key_P, primary);
    CHECK(rows->count() == 0);
    send(Qt::Key_Escape, QEvent::KeyPress);
    CHECK(window.windowTitle().startsWith("a.txt") && window.close());
    return 0;
}

int quickIdentity() {
    QWidget host;
    QListWidget list(&host);
    auto *files = new FileRows(&list, [] {}, [](int) {});
    list.setItemDelegate(files);
    auto batch = [](std::initializer_list<size_t> ids, bool pending = false) {
        vrs::Matches matches{};
        matches.task = vrs::Task::Quick;
        matches.pending = pending;
        for (auto id : ids)
            matches.rows.push_back(vrs::FileRow{id, "same", {}});
        return matches;
    };
    files->replace(batch({7, 8}), false, true);
    const QPersistentModelIndex first(list.currentIndex());
    CHECK(first.isValid() && first.data().toString() == "same");
    // El primer lote vacío de una búsqueda sigue pendiente. La interfaz
    // consultada por el lector debe seguir viva y sin un archivo accionable.
    for (int attempt = 0; attempt < 2; ++attempt) {
        files->replace(batch({}, true), false, false);
        CHECK(first.isValid() && list.currentRow() == -1 && list.selectedItems().isEmpty());
        CHECK(files->waiting() && list.isRowHidden(0) && first.flags() == Qt::NoItemFlags);
        CHECK(first.data().toString().isEmpty() && first.data(Qt::ToolTipRole).toString().isEmpty());
        CHECK(first.data(Qt::AccessibleTextRole).toString().isEmpty());
        CHECK(!first.data(Qt::UserRole).isValid() && !first.data(Qt::UserRole + 1).isValid());
    }
    files->replace(batch({7, 8}), false, false);
    CHECK(!files->waiting() && list.currentIndex() == first && !list.isRowHidden(0));
    CHECK(first.flags().testFlag(Qt::ItemIsEnabled) && first.data().toString() == "same");
    list.setCurrentRow(1);
    files->replace(batch({9, 7, 8, 10}), true, false);
    CHECK(list.currentRow() == 2);
    files->replace(batch({7, 10}), true, false);
    CHECK(list.currentRow() == -1);
    files->replace(batch({7, 10}), false, false);
    CHECK(list.currentRow() == 0);
    files->replace(batch({}, true), false, false);
    files->replace(batch({}), false, false);
    CHECK(!first.isValid() && list.count() == 0);
    return 0;
}

int quickAbbreviations() {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    CHECK(QDir(dir.path()).mkdir("src"));
    for (auto name : {"aa-scope.rs", "scope.rs", "QueryBitmapParser.rs", "src/quick_open.rs"}) {
        QFile file(dir.filePath(name));
        CHECK(file.open(QIODevice::WriteOnly));
    }
    Window window;
    CHECK(window.openProject(dir.path()));
    CHECK(window.openFile(dir.filePath("aa-scope.rs")));
    window.show();
    QApplication::processEvents();
    key(window, Qt::Key_P, Qt::ControlModifier);
    auto *query = window.findChild<QLineEdit *>("query");
    auto *matches = window.findChild<QListWidget *>("options");
    CHECK(query && query->isVisible() && matches);
    query->insert("scope.rs");
    QElapsedTimer timer;
    timer.start();
    while (matches->count() < 3 && timer.elapsed() < 3000) {
        QApplication::processEvents();
        QThread::msleep(10);
    }
    CHECK(matches->count() == 3 && matches->currentItem());
    CHECK(matches->currentItem()->text() == "scope.rs");
    const QPersistentModelIndex first(matches->currentIndex());
    query->selectAll();
    query->insert("SCOPE.RS");
    CHECK(matches->count() == 3 && first.isValid() && first == matches->currentIndex());
    CHECK(query->accessibleDescription().contains("Open to the Side"));
    QKeyEvent down(QEvent::KeyPress, Qt::Key_Down, {});
    QApplication::sendEvent(query, &down);
    CHECK(matches->currentItem()->text() == "aa-scope.rs");
    QApplication::sendEvent(query, &down);
    const auto relative = QDir::toNativeSeparators("src/quick_open.rs");
    CHECK(matches->currentItem()->text() == relative);
    CHECK(matches->currentItem()->data(Qt::AccessibleTextRole).toString() == relative);
    CHECK(matches->currentItem()->toolTip() == relative);
    query->selectAll();
    query->insert("qbp");
    CHECK(matches->count() == 1 && matches->currentItem());
    CHECK(matches->currentItem()->text() == "QueryBitmapParser.rs");
    QKeyEvent accept(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(query, &accept);
    QApplication::processEvents();
    CHECK(window.windowTitle().startsWith("QueryBitmapParser.rs"));
    CHECK(window.focusWidget() == window.editorAt(0));
    CHECK(window.close());
    return 0;
}

int quickLocation() {
    QTemporaryDir dir;
    QFile file(dir.filePath("large.txt"));
    CHECK(dir.isValid() && file.open(QIODevice::WriteOnly));
    const auto bytes = QStringLiteral("🌍abc\r\n").toUtf8().repeated(50000);
    CHECK(file.write(bytes) == bytes.size());
    file.close();
    Window window;
    window.show();
    CHECK(window.openProject(dir.path()));
    QApplication::processEvents();
    key(window, Qt::Key_P, Qt::ControlModifier);
    auto *query = window.findChild<QLineEdit *>("query");
    auto *matches = window.findChild<QListWidget *>("options");
    CHECK(query && matches && query->isVisible());
    query->insert("large.txt:40000:4");
    QElapsedTimer timer;
    timer.start();
    while (!matches->currentItem() && timer.elapsed() < 3000) {
        QApplication::processEvents();
        QThread::msleep(10);
    }
    CHECK(matches->currentItem() && matches->currentItem()->text() == "large.txt");
    QKeyEvent accept(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(query, &accept);
    CHECK(!query->isVisible() && window.progress().indexed < window.progress().bytes);
    auto *editor = window.editorAt(0);
    CHECK(editor && editor->cursor().row == 0);
    timer.restart();
    while (editor->cursor().row == 0 && timer.elapsed() < 5000) {
        QApplication::processEvents();
        QThread::msleep(10);
    }
    CHECK(editor->cursor().row == 39999 && editor->cursor().column == 3);
    CHECK(window.focusWidget() == editor && editor->verticalScrollBar()->value() > 0);
    CHECK(window.close());
    CHECK(file.open(QIODevice::ReadOnly) && file.readAll() == bytes);
    return 0;
}

int quickSide() {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    for (auto name : {"alpha.txt", "bravo.txt", "charlie.txt"}) {
        QFile file(dir.filePath(name));
        CHECK(file.open(QIODevice::WriteOnly));
    }
    Window window;
    CHECK(window.openProject(dir.path()));
    CHECK(window.openFile(dir.filePath("alpha.txt")));
    window.show();
    QApplication::processEvents();
    auto *query = window.findChild<QLineEdit *>("query");
    auto *matches = window.findChild<QListWidget *>("options");
    auto *side = window.findChild<QToolButton *>("openBeside");
    CHECK(query && matches && side);
    auto find = [&](QString name) {
        query->selectAll();
        query->insert(name);
        QElapsedTimer timer;
        timer.start();
        while (!matches->currentItem() && timer.elapsed() < 3000) {
            QApplication::processEvents();
            QThread::msleep(10);
        }
        QApplication::processEvents();
        return matches->count() == 1 && matches->currentItem()
            && matches->currentItem()->text() == name && side->isVisible()
            && side->accessibleName().contains(name)
            && matches->visualItemRect(matches->currentItem()).contains(
                matches->viewport()->mapFromGlobal(side->mapToGlobal(side->rect().center())));
    };
    key(window, Qt::Key_P, Qt::ControlModifier);
    CHECK(find("bravo.txt"));
    CHECK(query->accessibleDescription().contains(side->toolTip()));
    auto *button = QAccessible::queryAccessibleInterface(side);
    CHECK(button && button->role() == QAccessible::Button);
    CHECK(button->parent() && button->parent()->indexOfChild(button) >= 0);
    CHECK(button->actionInterface() && button->actionInterface()->actionNames().contains(
        QAccessibleActionInterface::pressAction()));
    query->insert("z");
    CHECK(matches->count() == 0 && !side->isVisible());
    CHECK(find("bravo.txt"));
    CHECK(window.focusWidget() == query);
    // No dejar que una liberación tardía abra una fila nueva en el mismo sitio.
    const auto point = side->rect().center();
    QMouseEvent press(QEvent::MouseButtonPress, point, side->mapToGlobal(point),
                      Qt::LeftButton, Qt::LeftButton, {});
    QApplication::sendEvent(side, &press);
    CHECK(side->isDown());
    CHECK(find("charlie.txt"));
    QMouseEvent release(QEvent::MouseButtonRelease, point, side->mapToGlobal(point),
                        Qt::LeftButton, Qt::NoButton, {});
    QApplication::sendEvent(side, &release);
    CHECK(window.groupCount() == 1 && query->isVisible());
    CHECK(matches->currentIndex().data(Qt::AccessibleTextRole).toString() == "charlie.txt");
    query->selectAll();
    query->insert(">Save");
    CHECK(query->accessibleDescription().isEmpty() && !side->isVisible());
    CHECK(find("bravo.txt"));
    QKeyEvent accept(QEvent::KeyPress, Qt::Key_Return, Qt::ControlModifier);
    QApplication::sendEvent(query, &accept);
    QApplication::processEvents();
    CHECK(window.groupCount() == 2 && window.focusWidget() == window.editorAt(1));
    CHECK(query->accessibleDescription().isEmpty());
    CHECK(window.windowTitle().startsWith("bravo.txt"));
    window.command("workbench.action.focusFirstEditorGroup");
    CHECK(window.windowTitle().startsWith("alpha.txt"));
    key(window, Qt::Key_P, Qt::ControlModifier);
    CHECK(find("charlie.txt"));
    click(side, side->rect().center());
    CHECK(window.groupCount() == 2 && window.focusWidget() == window.editorAt(1));
    CHECK(window.windowTitle().startsWith("charlie.txt"));
    window.command("workbench.action.closeActiveEditor");
    CHECK(window.windowTitle().startsWith("bravo.txt"));
    CHECK(window.close());
    return 0;
}

void pickerKey(QLineEdit *query, int code, const QString &text = {}) {
    QKeyEvent event(QEvent::KeyPress, code, {}, text);
    QApplication::sendEvent(query, &event);
    QApplication::processEvents();
}

int convertIndentation() {
    QTemporaryDir dir;
    QFile file(dir.filePath("indent.txt"));
    const auto original = QByteArray("\talpha\r\n\tbeta\r\n");
    CHECK(dir.isValid() && file.open(QIODevice::WriteOnly));
    CHECK(file.write(original) == original.size());
    file.close();
    Window window;
    CHECK(window.openFile(file.fileName()));
    window.show();
    QApplication::processEvents();
    auto *indent = window.findChild<QToolButton *>("indentationStatus");
    CHECK(indent && indent->text() == "Tab Size: 4");
    auto *editor = window.editorAt(0);
    CHECK(window.selectAt(editor->token(), {1, 5}, false));
    const auto revision = window.progress().revision;
    indent->click();
    auto *query = window.findChild<QLineEdit *>("query");
    auto *options = window.findChild<QListWidget *>("options");
    CHECK(query && options && options->isVisible() && options->count() == 7);
    CHECK(options->item(4)->text() == "Convert Indentation to Spaces");
    CHECK(options->item(5)->text() == "Convert Indentation to Tabs");
    pickerKey(query, Qt::Key_unknown, "convert indentation to s");
    CHECK(options->count() == 1 && options->currentItem()->text() == "Convert Indentation to Spaces");
    click(options->viewport(), options->visualItemRect(options->currentItem()).center());
    QApplication::processEvents();
    CHECK(!query->isVisible() && window.focusWidget() == editor);
    CHECK(indent->text() == "Spaces: 4" && editor->cursor().column == 8);
    CHECK(window.progress().revision == revision + 1);
    window.command("editor.action.indentationToSpaces");
    CHECK(window.progress().revision == revision + 1);
    window.command("undo");
    CHECK(editor->cursor().column == 5 && indent->text() == "Spaces: 4");
    CHECK(window.close());
    return 0;
}

// El primer evento de configuración de Wayland puede sustituir el tamaño solicitado.
bool showConfigured(Window &window) {
    window.show();
    QApplication::processEvents();
    if (!QGuiApplication::platformName().startsWith("wayland"))
        return true;
    QElapsedTimer timer;
    timer.start();
    while (!window.windowHandle()->isExposed() && timer.elapsed() < 3000) {
        QThread::msleep(5);
        QApplication::processEvents();
    }
    // Hyprland envía otro tamaño al añadir los bordes, ya con la ventana a la vista.
    QElapsedTimer stable;
    stable.start();
    for (auto size = window.size(); stable.elapsed() < 150 && timer.elapsed() < 3000;) {
        QThread::msleep(5);
        QApplication::processEvents();
        if (window.size() != size) {
            size = window.size();
            stable.start();
        }
    }
    return window.windowHandle()->isExposed();
}

int statusPosition() {
    QTemporaryDir dir;
    QFile file(dir.filePath("test.txt"));
    const auto bytes = QStringLiteral("a\tb e\u0301 🌍月🧑‍💻\r\nabc\r\n").toUtf8();
    CHECK(dir.isValid() && file.open(QIODevice::WriteOnly));
    CHECK(file.write(bytes) == bytes.size());
    file.close();

    Window window;
    CHECK(showConfigured(window));
    // Dejar sitio para toda la línea con tabuladores de ocho.
    if (window.width() < 640)
        window.command("workbench.action.toggleSidebarVisibility");
    window.command("workbench.action.toggleAuxiliaryBar");
    auto *button = window.findChild<QToolButton *>("cursorStatus");
    auto *query = window.findChild<QLineEdit *>("query");
    CHECK(button && query && !button->isVisible());
    CHECK(window.editorAt(0)->horizontalScrollBar()->maximum() == 0);
    CHECK(window.openFile(file.fileName()));
    QApplication::processEvents();
    auto *editor = window.editorAt(0);
    const auto revision = window.progress().revision;
    CHECK(button->isVisible() && button->text() == "Ln 1, Col 1");
    CHECK(window.selectAt(editor->token(), {0, 2}, false));
    CHECK(button->text() == "Ln 1, Col 5");
    auto *indent = window.findChild<QToolButton *>("indentationStatus");
    CHECK(indent && indent->isVisible() && indent->text() == "Spaces: 4");
    CHECK(indent->accessibleName().contains(indent->text()));
    const auto before = editor->inputMethodQuery(Qt::ImCursorRectangle).toRect();
    bool staleLabel = false;
    QString expectedLabel = "Select Action";
    QObject watcher;
    const auto track = QObject::connect(qApp, &QApplication::focusChanged, &watcher,
        [query, &staleLabel, &expectedLabel](QWidget *, QWidget *next) {
            if (next == query && (query->accessibleName() != expectedLabel
                || query->placeholderText() != query->accessibleName()))
                staleLabel = true;
        });
    indent->setFocus();
    QKeyEvent choose(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(indent, &choose);
    QApplication::processEvents();
    auto *options = window.findChild<QListWidget *>("options");
    CHECK(options && options->isVisible() && options->count() == 7);
    CHECK(query->accessibleName() == "Select Action" && window.focusWidget() == query);
    CHECK(options->currentRow() == 0 && options->item(0)->text() == "Indent Using Spaces");
    CHECK(options->item(0)->data(Qt::AccessibleDescriptionRole).toString() == "change view");
    expectedLabel = "Select Tab Size for Current File";
    pickerKey(query, Qt::Key_Return);
    QObject::disconnect(track);
    CHECK(!staleLabel);
    CHECK(query->accessibleName() == "Select Tab Size for Current File");
    CHECK(options->count() == 8 && options->currentRow() == 3);
    pickerKey(query, Qt::Key_End);
    CHECK(options->currentRow() == 3);
    pickerKey(query, Qt::Key_8, "8");
    CHECK(options->count() == 1 && options->currentItem()->text() == "8");
    pickerKey(query, Qt::Key_Escape);
    CHECK(!options->isVisible() && window.focusWidget() == editor);
    CHECK(indent->text() == "Spaces: 4" && window.progress().revision == revision);
    indent->click();
    pickerKey(query, Qt::Key_Return);
    pickerKey(query, Qt::Key_8, "8");
    pickerKey(query, Qt::Key_Return);
    CHECK(!query->isVisible() && window.focusWidget() == editor);
    CHECK(indent->text() == "Spaces: 8" && button->text() == "Ln 1, Col 9");
    CHECK(editor->horizontalScrollBar()->maximum() == 0);
    CHECK(editor->inputMethodQuery(Qt::ImCursorRectangle).toRect().x() > before.x());
    CHECK(window.progress().revision == revision);
    window.setIndentation(editor->token(), false, 4);
    CHECK(indent->text() == "Tab Size: 4" && button->text() == "Ln 1, Col 5");
    CHECK(editor->inputMethodQuery(Qt::ImCursorRectangle).toRect() == before);
    CHECK(window.selectAt(editor->token(), {1, 0}, false));
    CHECK(window.selectAt(editor->token(), {0, 0}, true));
    QApplication::processEvents();
    CHECK(button->text() == "Ln 1, Col 1 (14 selected)");
    auto *iface = QAccessible::queryAccessibleInterface(button);
    CHECK(iface && iface->text(QAccessible::Name).contains(button->text()));
    auto *actions = iface->actionInterface();
    const auto press = QAccessibleActionInterface::pressAction();
    CHECK(actions && actions->actionNames().contains(press));
    actions->doAction(press);
    QApplication::processEvents();
    CHECK(query->isVisible() && query->text() == ":" && window.focusWidget() == query);
    QKeyEvent escape(QEvent::KeyPress, Qt::Key_Escape, {});
    QApplication::sendEvent(query, &escape);
    QApplication::processEvents();
    CHECK(window.focusWidget() == button && button->text() == "Ln 1, Col 1 (14 selected)");
    QKeyEvent reopen(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(button, &reopen);
    QApplication::processEvents();
    CHECK(window.focusWidget() == query);
    QApplication::sendEvent(query, &escape);
    QApplication::processEvents();
    CHECK(window.focusWidget() == button);
    QApplication::sendEvent(button, &escape);
    CHECK(window.focusWidget() == editor);
    click(button, button->rect().center());
    CHECK(window.focusWidget() == query);
    query->setText(":2:3");
    QKeyEvent enter(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(query, &enter);
    QApplication::processEvents();
    CHECK(window.focusWidget() == editor && button->text() == "Ln 2, Col 3");
    CHECK(window.progress().revision == revision);
    CHECK(window.close());
    return 0;
}

int commandHistory(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    window.show();
    QApplication::processEvents();
    auto *query = window.findChild<QLineEdit *>("query");
    auto *rows = window.findChild<QListWidget *>("options");
    auto *sidebar = window.findChild<QListView *>("files");
    CHECK(query && rows && sidebar && sidebar->isVisible());
    const auto revision = window.progress().revision;
    const auto accept = [&] {
        QKeyEvent enter(QEvent::KeyPress, Qt::Key_Return, Qt::NoModifier);
        QApplication::sendEvent(query, &enter);
        QApplication::processEvents();
    };
    key(window, Qt::Key_F1);
    CHECK(rows->currentItem() && rows->currentItem()->text() == "Clear Command History");
    query->insert("tpsbv");
    CHECK(rows->count() == 1 && rows->currentItem()->text() == "View: Toggle Primary Side Bar Visibility");
    accept();
    CHECK(!sidebar->isVisible());
    for (bool confirm : {false, true}) {
        key(window, Qt::Key_F1);
        CHECK(rows->currentRow() == 0 && rows->count() > 1);
        CHECK(rows->currentItem()->text() == "View: Toggle Primary Side Bar Visibility");
        CHECK(rows->item(0)->data(Qt::AccessibleDescriptionRole).toString() == "recently used");
        CHECK(rows->item(1)->data(Qt::AccessibleDescriptionRole).toString() == "other commands");
        query->insert("Clear Command History");
        CHECK(rows->count() == 1 && rows->currentItem()->text() == "Clear Command History");
        bool asked = false;
        QTimer::singleShot(0, &window, [&asked, confirm] {
            if (auto *dialog = qobject_cast<QMessageBox *>(QApplication::activeModalWidget())) {
                asked = dialog->defaultButton() && dialog->defaultButton()->text() == "Clear";
                if (confirm && asked)
                    dialog->defaultButton()->click();
                else
                    dialog->reject();
            }
        });
        accept();
        CHECK(asked && window.focusWidget() == window.editorAt(0));
    }
    key(window, Qt::Key_F1);
    CHECK(rows->currentItem() && rows->currentItem()->text() == "Clear Command History");
    CHECK(rows->currentItem()->data(Qt::AccessibleDescriptionRole).toString().isEmpty());
    CHECK(window.progress().revision == revision && !sidebar->isVisible());
    return 0;
}

int quickPrefixes(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    CHECK(showConfigured(window));
    auto *panel = window.findChild<QWidget *>("panel");
    auto *sidebar = window.findChild<QListView *>("files");
    auto *query = window.findChild<QLineEdit *>("query");
    auto *rows = window.findChild<QListWidget *>("options");
    auto *maximize = window.findChild<QToolButton *>("maximizePanel");
    auto *close = window.findChild<QToolButton *>("closePanel");
    CHECK(panel && sidebar && query && rows && maximize && close);
    auto send = [&window](int code, Qt::KeyboardModifiers mods = {}, const QString &text = {}) {
        QKeyEvent event(QEvent::KeyPress, code, mods, text);
        QApplication::sendEvent(window.focusWidget(), &event);
        QApplication::processEvents();
    };
    auto *first = window.editorAt(0);
    const auto revision = window.progress().revision;
    send(Qt::Key_P, Qt::ControlModifier);
    CHECK(query->isVisible());
    query->insert(":150:5");
    CHECK(query->accessibleName() == "Go to Line" && first->verticalScrollBar()->value() > 0);
    query->selectAll();
    query->insert(">Toggle Panel");
    CHECK(first->verticalScrollBar()->value() == 0 && first->cursor().row == 0);
    CHECK(query->accessibleName() == "Command Palette");
    CHECK(rows->count() == 2 && rows->currentRow() == 0);
    send(Qt::Key_Down);
    CHECK(rows->currentRow() == 1);
    CHECK(rows->currentItem()->data(Qt::AccessibleTextRole).toString().endsWith("+J"));
    send(Qt::Key_Return);
    CHECK(panel->isVisible() && first->isVisible());
    const auto height = panel->height();
    send(Qt::Key_Backslash, Qt::ControlModifier);
    CHECK(window.groupCount() == 2);
    auto *second = window.editorAt(1);
    send(Qt::Key_Right);
    CHECK(second->cursor().column == 1);
    maximize->click();
    QApplication::processEvents();
    CHECK(panel->isVisible() && !first->isVisible() && !second->isVisible() && !sidebar->isVisible());
    CHECK(window.focusWidget() == panel && panel->height() > height);
    send(Qt::Key_Delete);
    send(Qt::Key_Z, {}, "z");
    CHECK(window.progress().revision == revision);
    send(Qt::Key_F1);
    CHECK(query->isVisible() && query->text() == ">");
    send(Qt::Key_Escape);
    CHECK(!query->isVisible() && window.focusWidget() == panel);
    send(Qt::Key_Delete);
    CHECK(window.progress().revision == revision);
    send(Qt::Key_F1);
    CHECK(query->isVisible());
    query->insert("Toggle Maximized Panel");
    CHECK(rows->count() == 1);
    send(Qt::Key_Return);
    CHECK(first->isVisible() && second->isVisible() && sidebar->isVisible() && panel->isVisible());
    CHECK(window.focusWidget() == second && second->cursor().column == 1);
    CHECK(window.editorAt(0) == first && window.editorAt(1) == second);
    CHECK(qAbs(panel->height() - height) <= 1);
    send(Qt::Key_F1);
    send(Qt::Key_Backspace);
    CHECK(query->accessibleName().contains("Search files") && query->text().isEmpty());
    query->insert(">zzzzzzzz");
    send(Qt::Key_Return);
    CHECK(query->isVisible() && rows->count() == 0);
    send(Qt::Key_Escape);
    send(Qt::Key_B, Qt::ControlModifier);
    CHECK(!sidebar->isVisible());
    maximize->click();
    QApplication::processEvents();
    send(Qt::Key_J, Qt::ControlModifier);
    CHECK(!panel->isVisible() && !sidebar->isVisible() && second->isVisible());
    window.command("workbench.action.toggleMaximizedPanel");
    CHECK(!second->isVisible() && panel->isVisible());
    close->click();
    QApplication::processEvents();
    CHECK(!panel->isVisible() && second->isVisible() && window.focusWidget() == second);
    CHECK(window.progress().revision == revision && window.close());
    return 0;
}

int panelButtons(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    window.show();
    QApplication::processEvents();
    auto *left = window.findChild<QToolButton *>("togglePrimary");
    auto *bottom = window.findChild<QToolButton *>("toggleBottom");
    auto *right = window.findChild<QToolButton *>("toggleSecondary");
    auto *close = window.findChild<QToolButton *>("closeSecondary");
    auto *files = window.findChild<QListView *>("files");
    auto *panel = window.findChild<QWidget *>("panel");
    CHECK(left && bottom && right && close && files && panel);
    auto matches = [](QToolButton *button, bool visible) {
        auto *info = QAccessible::queryAccessibleInterface(button);
        return info && info->state().checkable && bool(info->state().checked) == visible
            && !info->text(QAccessible::Name).isEmpty() && !button->icon().isNull();
    };
    auto consistent = [&] {
        return matches(left, files->isVisible()) && matches(bottom, panel->isVisible())
            && matches(right, close->isVisible());
    };
    auto *editor = window.editorAt(0);
    const auto revision = window.progress().revision;
    CHECK(consistent() && left->isChecked() && right->isChecked() && !bottom->isChecked());
    const auto secondaryKeys = Qt::ControlModifier | Qt::AltModifier;
    key(window, Qt::Key_B, secondaryKeys);
    CHECK(consistent() && left->isChecked() && !right->isChecked() && !bottom->isChecked());
    CHECK(window.focusWidget() == editor && window.progress().revision == revision);
    window.command("workbench.action.toggleAuxiliaryBar");
    CHECK(consistent() && right->isChecked());
    auto from = [&](QWidget *source) {
        source->setFocus();
        const bool initial = right->isChecked();
        QKeyEvent event(QEvent::KeyPress, Qt::Key_B, secondaryKeys);
        QApplication::sendEvent(source, &event);
        QApplication::processEvents();
        return consistent() && right->isChecked() != initial && window.focusWidget() == source;
    };
    const auto lateToggle = [&](QWidget *source) {
        const bool initial = right->isChecked();
        QKeyEvent event(QEvent::KeyPress, Qt::Key_B, secondaryKeys);
        QApplication::sendEvent(source, &event);
        return event.isAccepted() && consistent() && right->isChecked() == initial
            && window.focusWidget() == editor;
    };
    CHECK(from(files) && from(files));
    editor->setFocus();
    CHECK(lateToggle(files));
    window.command("actions.find");
    auto *search = window.findChild<QLineEdit *>("searchText");
    CHECK(search && search->isVisible() && from(search) && from(search));
    QKeyEvent escape(QEvent::KeyPress, Qt::Key_Escape, {});
    QApplication::sendEvent(search, &escape);
    CHECK(window.focusWidget() == editor);
    for (auto *button : {left, bottom, right}) {
        auto *action = QAccessible::queryAccessibleInterface(button)->actionInterface();
        const auto toggle = QAccessibleActionInterface::toggleAction();
        CHECK(action && action->actionNames().contains(toggle));
        const bool initial = button->isChecked();
        action->doAction(toggle);
        CHECK(consistent() && button->isChecked() != initial);
        action->doAction(toggle);
        CHECK(consistent() && button->isChecked() == initial);
    }
    key(window, Qt::Key_B, Qt::ControlModifier);
    CHECK(consistent() && !left->isChecked());
    CHECK(lateToggle(files));
    click(left, left->rect().center());
    CHECK(consistent() && left->isChecked());
    click(close, close->rect().center());
    CHECK(consistent() && !right->isChecked());
    click(right, right->rect().center());
    CHECK(consistent() && right->isChecked());
    key(window, Qt::Key_J, Qt::ControlModifier);
    CHECK(consistent() && bottom->isChecked());
    CHECK(from(panel) && from(panel));
    editor->setFocus();
    CHECK(lateToggle(panel));
    window.command("workbench.action.toggleMaximizedPanel");
    CHECK(consistent() && !left->isChecked() && !right->isChecked() && bottom->isChecked());
    window.command("workbench.action.toggleMaximizedPanel");
    CHECK(consistent() && left->isChecked() && right->isChecked() && bottom->isChecked());
    // Una zona oculta por el panel maximizado debe aparecer con un solo clic.
    for (auto *button : {left, right}) {
        window.command("workbench.action.toggleMaximizedPanel");
        CHECK(!button->isChecked());
        click(button, button->rect().center());
        CHECK(consistent() && button->isChecked() && editor->isVisible());
    }
    click(bottom, bottom->rect().center());
    CHECK(consistent() && !bottom->isChecked());
    CHECK(window.focusWidget() == editor && window.progress().revision == revision);
    return 0;
}

int restoredSide(const QTemporaryDir &dir) {
    QTemporaryDir profile;
    CHECK(profile.isValid());
    const auto file = profile.filePath("vista 東京.ini");
    int width = 0;
    for (int start = 0; start < 3; ++start) {
        QSettings preferences(file, QSettings::IniFormat);
        Window window(&preferences);
        CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
        CHECK(showConfigured(window));
        auto *tree = window.findChild<QListView *>("files");
        auto *activity = window.findChild<QToolButton *>("activityFiles");
        auto *primary = window.findChild<QToolButton *>("togglePrimary");
        auto *secondary = window.findChild<QToolButton *>("toggleSecondary");
        CHECK(tree && tree->isVisible() && activity && primary && secondary);
        const auto x = [&window](QWidget *widget) { return widget->mapTo(&window, QPoint()).x(); };
        const bool right = start == 1;
        CHECK((x(tree) > x(window.editorAt(0))) == right);
        CHECK((x(activity) > x(tree)) == right);
        auto *bar = activity->parentWidget();
        const auto border = QColor("#252526");
        const auto checkFrame = [bar, right, border](bool attached) {
            QImage image(bar->size(), QImage::Format_RGB32);
            image.fill(Qt::transparent);
            bar->render(&image);
            const int edge = image.width() - 1;
            const auto outer = right ? edge : 0;
            return image.pixelColor(outer, 20) == border
                && image.pixelColor(outer, 1) != border
                && (image.pixelColor(edge - outer, 1) == border) == attached;
        };
        CHECK(bar->width() == 44 && checkFrame(true));
        const auto buttonPosition = activity->pos();
        window.command("workbench.action.toggleSidebarVisibility");
        CHECK(checkFrame(false) && activity->pos() == buttonPosition);
        window.command("workbench.action.toggleSidebarVisibility");
        CHECK(checkFrame(true) && activity->pos() == buttonPosition);
        CHECK((x(primary) > x(secondary)) == right);
        if (start == 0) {
            CHECK(!QFile::exists(file));
            width = tree->width();
        }
        CHECK(width == tree->width());
        if (start != 2)
            window.command("workbench.action.toggleSidebarPosition");
        CHECK(window.close());
    }
    QSettings other(profile.filePath("otro.ini"), QSettings::IniFormat);
    other.setValue("workbench/sideBarLocation", "unknown");
    Window isolated(&other);
    CHECK(isolated.openProject(dir.path()));
    isolated.show();
    QApplication::processEvents();
    auto *bar = isolated.findChild<QToolButton *>("activityFiles");
    CHECK(bar && bar->mapTo(&isolated, QPoint()).x() < isolated.width() / 2);
    CHECK(isolated.close());
    CHECK(other.value("workbench/sideBarLocation").toString() == "unknown");

    // El padre es un archivo. El cambio local debe funcionar sin sobrescribirlo.
    QSettings blocked(file + "/vista.ini", QSettings::IniFormat);
    Window temporary(&blocked);
    temporary.show();
    temporary.command("workbench.action.toggleSidebarPosition");
    QApplication::processEvents();
    CHECK(blocked.status() == QSettings::AccessError);
    CHECK(temporary.statusBar()->currentMessage().contains("barra lateral"));
    CHECK(temporary.close() && QFileInfo(file).isFile());
    return 0;
}

bool groupVisible(Window &window, Editor *editor, bool requireFocus = true) {
    // El reparto del espacio y el ajuste de la barra generan eventos sucesivos.
    QElapsedTimer timer;
    timer.start();
    auto *text = editor->viewport();
    do {
        QApplication::processEvents();
        const int y = text->height() / 2;
        if ((!requireFocus || window.focusWidget() == editor)
            && text->visibleRegion().contains(QPoint(3, y))
            && text->visibleRegion().contains(QPoint(text->width() - 4, y)))
            return true;
        QThread::msleep(5);
    } while (timer.elapsed() < 1000);
    return false;
}

int narrowSplit(int width = 640) {
    QTemporaryDir dir;
    CHECK(dir.isValid());
    const auto path = dir.filePath("test.txt");
    {
        QFile file(path);
        CHECK(file.open(QIODevice::WriteOnly) && file.write("abc") == 3);
    }
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(path));
    window.resize(width, 400);
    CHECK(showConfigured(window));
    const auto assigned = window.size();
    window.command("workbench.action.splitEditor");
    QApplication::processEvents();
    CHECK(window.groupCount() == 2);
    window.command("workbench.action.findInFiles");
    QApplication::processEvents();
    auto *query = window.findChild<QLineEdit *>("searchText");
    CHECK(query && query->isVisible() && window.focusWidget() == query);
    CHECK(window.minimumSizeHint().width() <= width);
    CHECK(window.size() == assigned);
    CHECK(query->width() >= 24);
    CHECK(window.editorAt(0)->viewport()->width() > 70);
    CHECK(window.editorAt(1)->viewport()->width() > 70);
    window.command("workbench.view.explorer");
    window.command("workbench.action.focusSecondEditorGroup");
    CHECK(window.focusWidget() == window.editorAt(1));
    CHECK(groupVisible(window, window.editorAt(1)));
    if (window.width() >= 640)
        CHECK(groupVisible(window, window.editorAt(0), false));
    QKeyEvent insert(QEvent::KeyPress, Qt::Key_unknown, {}, QStringLiteral("東京"));
    QApplication::sendEvent(window.editorAt(1), &insert);
    window.command("workbench.action.focusFirstEditorGroup");
    CHECK(window.focusWidget() == window.editorAt(0));
    CHECK(groupVisible(window, window.editorAt(0)) && window.size() == assigned);
    window.command("workbench.action.files.save");
    CHECK(window.close());
    QFile saved(path);
    CHECK(saved.open(QIODevice::ReadOnly) && saved.readAll() == QStringLiteral("東京abc").toUtf8());
    return 0;
}

int wideFont() {
    // Windows sin fuentes instaladas usa caracteres mucho más anchos. Ampliar
    // el espaciado reproduce el caso con cualquier fuente del sistema.
    const auto original = QApplication::font();
    auto wide = original;
    wide.setLetterSpacing(QFont::AbsoluteSpacing, 6);
    QApplication::setFont(wide);
    const int result = narrowSplit();
    QApplication::setFont(original);
    return result;
}

int groupOrder(Window &window, int focused) {
    auto *groups = QAccessible::queryAccessibleInterface(window.editorAt(0)->parentWidget()->parentWidget());
    CHECK(groups);
    QList<QObject *> order;
    for (int i = 0; i < groups->childCount(); ++i) {
        for (int j = 0; j < window.groupCount(); ++j)
            if (groups->child(i)->object() == window.editorAt(j)->parentWidget())
                order.append(window.editorAt(j));
    }
    CHECK(order.size() == window.groupCount());
    int away = 0;
    for (int i = 0; i < window.groupCount(); ++i) {
        CHECK(order[i] == window.editorAt(i));
        const auto state = QAccessible::queryAccessibleInterface(window.editorAt(i))->state();
        // Sin gestor de ventanas, Xvfb nunca activa la ventana.
        CHECK(!state.invisible && state.focused == (i == focused && window.isActiveWindow()));
        CHECK(bool(state.offscreen) == window.editorAt(i)->viewport()->visibleRegion().isEmpty());
        away += state.offscreen;
    }
    // Un compositor puede imponer una ventana en la que quepan todos.
    CHECK(window.width() > 640 || (away > 0) == (window.groupCount() > 4));
    return 0;
}

int manyGroups(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    window.resize(640, 400);
    CHECK(showConfigured(window));
    auto *first = window.editorAt(0);
    first->restoreScroll({0, 50, 0});
    const auto assigned = window.size();
    for (int i = 1; i < 15; ++i) {
        window.command("workbench.action.splitEditor");
        CHECK(window.groupCount() == i + 1);
        CHECK(groupVisible(window, window.editorAt(i)));
        CHECK(window.size() == assigned);
    }
    CHECK(groupOrder(window, 14) == 0);
    window.command("workbench.action.focusFirstEditorGroup");
    CHECK(groupVisible(window, first) && first->scrollPosition().row == 50);
    CHECK(groupOrder(window, 0) == 0);
    window.command("workbench.action.focusSecondEditorGroup");
    CHECK(groupVisible(window, window.editorAt(1)));
    window.command("workbench.action.focusFirstEditorGroup");
    for (int i = 14; i >= 1; --i) {
        window.command("workbench.action.closeActiveEditor");
        CHECK(window.groupCount() == i && window.size() == assigned);
        CHECK(groupVisible(window, window.editorAt(0)));
    }
    CHECK(window.close());
    return 0;
}

int narrowColumns(const QTemporaryDir &dir, bool right) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    // Esta secuencia parte de 1280 sin que el compositor reduzca antes las barras.
    window.setAttribute(Qt::WA_DontShowOnScreen);
    window.show();
    QApplication::processEvents();
    if (right)
        window.command("workbench.action.toggleSidebarPosition");
    auto *columns = window.findChild<QSplitter *>("workbenchColumns");
    CHECK(columns && columns->count() == 3);
    auto *shell = window.centralWidget();
    // El compositor puede imponer otro tamaño a la ventana nativa.
    const auto widths = [=](int width) {
        shell->resize(width, 600);
        auto sizes = columns->sizes();
        if (right)
            std::swap(sizes.first(), sizes.last());
        return sizes;
    };
    auto *header = window.findChild<QToolButton *>("projectHeader");
    CHECK(header && header->accessibleName() == QDir(dir.path()).dirName());
    CHECK(widths(1280) == QList<int>({300, 628, 292}));
    const auto revision = window.progress().revision;
    auto *focus = window.focusWidget();
    auto *handle = columns->handle(right ? 1 : 2);
    const auto start = handle->rect().center();
    const auto end = start + QPoint(right ? 50 : -50, 0);
    const auto drag = [handle](QPoint pos, QEvent::Type type) {
        const auto button = type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton;
        const auto buttons = type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton;
        QMouseEvent event(type, pos, handle->mapToGlobal(pos), button, buttons, {});
        QApplication::sendEvent(handle, &event);
    };
    drag(start, QEvent::MouseButtonPress);
    drag(end, QEvent::MouseMove);
    drag(start, QEvent::MouseButtonRelease);
    CHECK(widths(900) == QList<int>({282, 216, 342}));
    CHECK(widths(820) == QList<int>({202, 216, 342}));
    CHECK(widths(1280) == QList<int>({202, 676, 342}));
    const int minimum = std::max(170, columns->widget(right ? 2 : 0)->minimumSizeHint().width());
    CHECK(widths(700) == QList<int>({minimum, 216, 424 - minimum}));
    CHECK(widths(1280) == QList<int>({minimum, 796, 424 - minimum}));
    CHECK(window.focusWidget() == focus && window.progress().revision == revision);
    CHECK(window.close());
    return 0;
}

int primarySide(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    window.resize(1280, 800);
    CHECK(showConfigured(window));
    auto *files = window.findChild<QToolButton *>("activityFiles");
    auto *tree = window.findChild<QListView *>("files");
    auto *primary = window.findChild<QToolButton *>("togglePrimary");
    auto *secondary = window.findChild<QToolButton *>("toggleSecondary");
    auto *query = window.findChild<QLineEdit *>("query");
    auto *rows = window.findChild<QListWidget *>("options");
    CHECK(files && tree && primary && secondary && query && rows);
    auto *editor = window.editorAt(0);
    const auto send = [&window](int code, Qt::KeyboardModifiers mods = {}) {
        QKeyEvent event(QEvent::KeyPress, code, mods);
        QApplication::sendEvent(window.focusWidget(), &event);
        QApplication::processEvents();
    };
    const auto x = [&window](QWidget *w) { return w->mapTo(&window, QPoint()).x(); };
    window.commit(editor->token(), "ñ");
    send(Qt::Key_Right, Qt::ShiftModifier);
    const auto revision = window.progress().revision;
    const auto initial = tree->width();
    CHECK(x(files) < x(tree) && x(tree) < x(editor));
    send(Qt::Key_F1);
    query->insert("Toggle Primary Side Bar Visibility");
    CHECK(rows->count() == 5 && rows->currentRow() == 0);
    CHECK(rows->item(1)->data(Qt::AccessibleDescriptionRole).toString() == "similar commands");
    send(Qt::Key_Down);
    send(Qt::Key_Down);
    bool unexpectedFocus = false;
    const auto track = QObject::connect(qApp, &QApplication::focusChanged, &window,
        [&](QWidget *, QWidget *now) {
            if (now && now != editor && now != query)
                unexpectedFocus = true;
        });
    send(Qt::Key_Return);
    QObject::disconnect(track);
    CHECK(!unexpectedFocus);
    CHECK(rows->currentRow() == -1 && !query->isVisible());
    CHECK(x(editor) < x(tree) && x(tree) < x(files) && x(secondary) < x(primary));
    CHECK(tree->width() == initial && primary->isChecked() && secondary->isChecked());
    for (int i = 0; i < 2; ++i) {
        window.command("workbench.action.closeSidebar");
        CHECK(!tree->isVisible() && !primary->isChecked() && secondary->isChecked());
    }
    send(Qt::Key_F1);
    query->insert("Close Primary Side Bar");
    CHECK(rows->count() == 0 && query->isVisible());
    send(Qt::Key_Escape);
    CHECK(!tree->isVisible() && secondary->isChecked());
    send(Qt::Key_F1);
    query->insert("Toggle Primary Side Bar Visibility");
    send(Qt::Key_Down);
    CHECK(rows->currentRow() == 1);
    send(Qt::Key_Escape);
    CHECK(rows->currentRow() == -1 && !query->isVisible() && window.focusWidget() == editor);
    window.command("workbench.action.toggleSidebarPosition");
    QApplication::processEvents();
    CHECK(!tree->isVisible() && x(primary) < x(secondary));
    send(Qt::Key_0, Qt::ControlModifier);
    CHECK(tree->isVisible() && x(tree) < x(editor) && x(files) < x(tree));
    CHECK(window.focusWidget() == tree && tree->width() == initial);
    send(Qt::Key_1, Qt::ControlModifier);
    CHECK(window.focusWidget() == editor && window.progress().revision == revision);
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(text && text->selectionCount() == 1 && text->text(0, 1) == "ñ");
    window.command("undo");
    CHECK(window.close());
    return 0;
}

int activityViews(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()) && window.openFile(dir.filePath("a.txt")));
    window.show();
    QApplication::processEvents();
    auto *files = window.findChild<QToolButton *>("activityFiles");
    auto *search = window.findChild<QToolButton *>("activitySearch");
    auto *extensions = window.findChild<QToolButton *>("activityExtensions");
    auto *tree = window.findChild<QListView *>("files");
    auto *query = window.findChild<QLineEdit *>("searchText");
    auto *filter = window.findChild<QLineEdit *>("extensions");
    CHECK(files && search && extensions && tree && query && filter);
    auto active = [=](QToolButton *expected) {
        for (auto *button : {files, search, extensions}) {
            auto *info = QAccessible::queryAccessibleInterface(button);
            if (!info || !info->state().checkable || bool(info->state().checked) != (button == expected))
                return false;
        }
        return true;
    };
    auto press = [&window](int code, Qt::KeyboardModifiers modifiers) {
        QKeyEvent event(QEvent::KeyPress, code, modifiers);
        QApplication::sendEvent(window.focusWidget(), &event);
        QApplication::processEvents();
    };
    const auto revision = window.progress().revision;
    CHECK(active(files));
    press(Qt::Key_Backslash, Qt::ControlModifier);
    CHECK(window.groupCount() == 2);
    auto *editor = window.editorAt(1);
    press(Qt::Key_Right, Qt::ShiftModifier);
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(text && text->selectionCount() == 1);
    const auto showFiles = [&press] { press(Qt::Key_E, Qt::ControlModifier | Qt::ShiftModifier); };
    press(Qt::Key_B, Qt::ControlModifier);
    CHECK(!tree->isVisible());
    showFiles();
    CHECK(active(files) && window.focusWidget() == tree);
    showFiles();
    CHECK(active(files) && window.focusWidget() == editor && tree->isVisible());
    for (auto *button : {search, extensions}) {
        auto *field = button == search ? query : filter;
        click(button, button->rect().center());
        CHECK(active(button) && window.focusWidget() == field);
        field->insert("東京");
        window.command("workbench.action.closeSidebar");
        CHECK(!field->isVisible() && window.focusWidget() == editor);
        press(Qt::Key_0, Qt::ControlModifier);
        CHECK(active(button) && window.focusWidget() == field && field->text() == "東京");
        press(Qt::Key_B, Qt::ControlModifier);
        CHECK(!field->isVisible() && active(nullptr) && window.focusWidget() == editor);
        press(Qt::Key_B, Qt::ControlModifier);
        CHECK(field->isVisible() && active(button) && window.focusWidget() == editor);
        click(button, button->rect().center());
        CHECK(!field->isVisible() && active(nullptr) && window.focusWidget() == editor);
        click(button, button->rect().center());
        CHECK(active(button) && window.focusWidget() == field && field->text() == "東京");
        showFiles();
        CHECK(active(files) && window.focusWidget() == tree && field->text() == "東京");
        showFiles();
        CHECK(window.focusWidget() == editor && tree->isVisible());
    }
    window.command("workbench.view.explorer");
    CHECK(active(files) && window.focusWidget() == tree);
    click(files, files->rect().center());
    CHECK(active(nullptr) && window.focusWidget() == editor && !tree->isVisible());
    click(files, files->rect().center());
    CHECK(active(files) && window.focusWidget() == tree);
    window.command("workbench.action.toggleMaximizedPanel");
    CHECK(active(nullptr) && !tree->isVisible());
    click(files, files->rect().center());
    CHECK(active(files) && tree->isVisible() && window.focusWidget() == tree);
    auto *project = window.findChild<QToolButton *>("projectHeader");
    CHECK(project);
    click(project, project->rect().center());
    CHECK(!tree->isVisible() && window.focusWidget() == project);
    showFiles();
    CHECK(window.focusWidget() == editor);
    showFiles();
    CHECK(window.focusWidget() == project && !tree->isVisible());
    showFiles();
    CHECK(window.focusWidget() == editor && active(files));
    CHECK(text->selectionCount() == 1 && editor->cursor().column == 1);
    CHECK(window.progress().revision == revision && window.close());
    return 0;
}

int explorerKeys(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()));
    window.show();
    QApplication::processEvents();
    auto *tree = window.findChild<QListView *>("files");
    CHECK(tree);
    auto select = [tree](int row, bool twice = false) {
        click(tree->viewport(), tree->visualRect(tree->model()->index(row, 0)).center(), twice);
    };
    auto send = [&window](int code, Qt::KeyboardModifiers modifiers = {}) {
        QKeyEvent event(QEvent::KeyPress, code, modifiers);
        QApplication::sendEvent(window.focusWidget(), &event);
        QApplication::processEvents();
    };
    select(1);
    CHECK(window.focusWidget() == tree);
    const auto bytes = window.progress().bytes;
    send(Qt::Key_Down);
    CHECK(tree->currentIndex().data().toString() == "b.txt");
    CHECK(tree->selectionModel()->isRowSelected(1));
    send(Qt::Key_Up);
    CHECK(tree->currentIndex().row() == 1);
    send(Qt::Key_Down);
    CHECK(window.windowTitle().startsWith("a.txt"));
    send(Qt::Key_Return);
    CHECK(window.focusWidget() == window.editorAt(0));
    CHECK(window.windowTitle().startsWith("b.txt"));
    CHECK(tree->selectionModel()->isRowSelected(2));
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2);
    select(0);
    CHECK(tree->model()->rowCount() == 4 && tree->currentIndex().row() == 0);
    send(Qt::Key_Right);
    CHECK(tree->currentIndex().data().toString() == "c.txt");
    send(Qt::Key_Left);
    CHECK(tree->currentIndex().row() == 0);
    send(Qt::Key_Left);
    CHECK(tree->model()->rowCount() == 3 && tree->currentIndex().row() == 0);
    send(Qt::Key_Right);
    send(Qt::Key_Right);
    CHECK(tree->currentIndex().data().toString() == "c.txt");
    CHECK(window.windowTitle().startsWith("b.txt"));
    send(Qt::Key_Enter, Qt::KeypadModifier);
    CHECK(window.windowTitle().startsWith("c.txt") && tabs->count() == 3);
    CHECK(window.focusWidget() == window.editorAt(0));
    select(2);
    send(Qt::Key_Delete);
    send(Qt::Key_X, Qt::ControlModifier);
    CHECK(window.progress().bytes == bytes && window.windowTitle().startsWith("a.txt"));
    send(Qt::Key_P, Qt::ControlModifier);
    auto *query = window.findChild<QLineEdit *>("query");
    CHECK(query && query->isVisible() && window.focusWidget() == query);
    send(Qt::Key_Escape);
    select(3, true);
    CHECK(window.focusWidget() == window.editorAt(0) && window.windowTitle().startsWith("b.txt"));
    CHECK(window.close());
    return 0;
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    CHECK(quickIdentity() == 0);
    CHECK(quickRecent() == 0);
    CHECK(quickAbbreviations() == 0);
    CHECK(quickSide() == 0);
    CHECK(quickLocation() == 0);
    QTemporaryDir dir;
    CHECK(dir.isValid() && QDir(dir.path()).mkdir("src"));
    for (auto name : {"a.txt", "b.txt", "src/c.txt"}) {
        QFile file(dir.filePath(name));
        CHECK(file.open(QIODevice::WriteOnly));
        const auto lines = (QByteArray(300, 'a') + "\n").repeated(200);
        CHECK(file.write(lines) == lines.size());
    }
    CHECK(panelButtons(dir) == 0);
    CHECK(narrowSplit() == 0);
    CHECK(narrowSplit(375) == 0);
    CHECK(wideFont() == 0);
    CHECK(manyGroups(dir) == 0);
    CHECK(activityViews(dir) == 0);
    CHECK(narrowColumns(dir, false) == 0);
    CHECK(narrowColumns(dir, true) == 0);
    CHECK(primarySide(dir) == 0);
    CHECK(restoredSide(dir) == 0);
    CHECK(explorerKeys(dir) == 0);
    CHECK(commandHistory(dir) == 0);
    CHECK(quickPrefixes(dir) == 0);
    CHECK(statusPosition() == 0);
    CHECK(convertIndentation() == 0);
    {
        Window standalone;
        CHECK(standalone.openFile(dir.filePath("a.txt")));
        CHECK(standalone.openFile(dir.filePath("b.txt")));
        CHECK(showConfigured(standalone));
        auto *files = standalone.findChild<QListView *>("files");
        CHECK(files && !files->isVisible());
        const auto full = standalone.editorAt(0)->width();
        key(standalone, Qt::Key_B, Qt::ControlModifier);
        CHECK(files->isVisible() && standalone.editorAt(0)->width() < full);
        CHECK(standalone.openFile(dir.filePath("src/c.txt")));
        CHECK(files->isVisible());
        key(standalone, Qt::Key_B, Qt::ControlModifier);
        CHECK(!files->isVisible());
        CHECK(standalone.openProject(dir.path()));
        app.processEvents();
        CHECK(files->isVisible() && files->model()->rowCount() == 4);
        CHECK(files->currentIndex().data().toString() == "c.txt");

        auto *bar = standalone.findChild<QMenuBar *>();
        auto *compact = standalone.findChild<QToolButton *>("compactMenu");
        auto *quick = standalone.findChild<QPushButton *>("commandCenter");
        CHECK(bar && quick && !quick->accessibleName().isEmpty());
        const bool global = bar->isNativeMenuBar();
        if (global) {
            CHECK(standalone.menuWidget() == bar && !compact);
        } else {
            CHECK(compact && compact->menu() && !compact->accessibleName().isEmpty());
        }
        // Redimensionar el componente también en compositores que maximizan la ventana.
        auto *header = quick->parentWidget();
        header->resize(820, header->height());
        CHECK(quick->width() == 312 && !bar->actions().isEmpty());
        CHECK(quick->x() == (app.platformName() == "xcb" ? 219 : 280));
        if (!global) {
            CHECK(!bar->isVisible() && compact->isVisible());
            CHECK(compact->menu()->actions() == bar->actions());
            CHECK(compact->geometry().right() < quick->x());
        }
        click(quick, quick->rect().center());
        auto *query = standalone.findChild<QLineEdit *>("query");
        CHECK(query && query->isVisible() && query->placeholderText().contains("Search files"));
        QKeyEvent escape(QEvent::KeyPress, Qt::Key_Escape, {});
        QApplication::sendEvent(query, &escape);
        app.processEvents();
        CHECK(!query->isVisible());
        header->resize(1440, header->height());
        if (!global) {
            CHECK(bar->isVisible() && !compact->isVisible());
            CHECK(bar->geometry().right() < quick->x());
            quick->setFocus(Qt::TabFocusReason);
            header->resize(820, header->height());
            CHECK(standalone.focusWidget() == quick);
            header->resize(1440, header->height());
            CHECK(standalone.focusWidget() == quick);
            bar->setFocus(Qt::TabFocusReason);
            CHECK(standalone.focusWidget() == bar);
            QList<QWidget *> changes;
            QObject observer;
            QObject::connect(&app, &QApplication::focusChanged, &observer,
                [&changes](QWidget *, QWidget *next) { changes.append(next); });
            header->resize(820, header->height());
            CHECK(standalone.focusWidget() == compact);
            header->resize(1440, header->height());
            CHECK(standalone.focusWidget() == bar);
            if (standalone.isActiveWindow())
                CHECK(changes == QList<QWidget *>({compact, bar}));
        }
    }

    {
        Window quick;
        CHECK(quick.openProject(dir.path()));
        CHECK(quick.openFile(dir.filePath("a.txt")));
        quick.show();
        app.processEvents();
        auto *files = quick.findChild<QListView *>("files");
        auto *query = quick.findChild<QLineEdit *>("query");
        auto *matches = quick.findChild<QListWidget *>("options");
        CHECK(files && query && matches && files->model()->rowCount() == 3);
        CHECK(files->currentIndex().data().toString() == "a.txt");
        for (int code : {Qt::Key_Escape, Qt::Key_Return}) {
            key(quick, Qt::Key_P, Qt::ControlModifier);
            CHECK(query->isVisible());
            QKeyEvent search(QEvent::KeyPress, Qt::Key_C, {}, "c.txt");
            QApplication::sendEvent(query, &search);
            QElapsedTimer timer;
            timer.start();
            while (!matches->currentItem() && timer.elapsed() < 3000) {
                app.processEvents();
                QThread::msleep(10);
            }
            CHECK(matches->count() == 1 && files->model()->rowCount() == 3);
            QKeyEvent finish(QEvent::KeyPress, code, {});
            QApplication::sendEvent(query, &finish);
            app.processEvents();
            CHECK(!query->isVisible());
            if (code == Qt::Key_Escape)
                CHECK(files->currentIndex().data().toString() == "a.txt");
        }
        CHECK(files->model()->rowCount() == 4);
        CHECK(files->currentIndex().data().toString() == "c.txt");
        CHECK(quick.focusWidget() == quick.editorAt(0));
        click(files->viewport(), files->visualRect(files->model()->index(0, 0)).center());
        CHECK(files->model()->rowCount() == 3);
        key(quick, Qt::Key_Home);
        CHECK(files->model()->rowCount() == 3);
        key(quick, Qt::Key_B, Qt::ControlModifier);
        CHECK(quick.openFile(dir.filePath("a.txt")));
        CHECK(quick.openFile(dir.filePath("src/c.txt")));
        CHECK(!files->isVisible());
        key(quick, Qt::Key_B, Qt::ControlModifier);
        CHECK(files->isVisible() && files->currentIndex().data().toString() == "c.txt");
    }

    Window window;
    CHECK(window.openProject(dir.path()));
    CHECK(showConfigured(window));
    auto *tree = window.findChild<QListView *>("files");
    auto *tabs = window.findChild<QTabBar *>();
    auto *recent = window.findChild<QListWidget *>("recents");
    auto *panel = window.findChild<QWidget *>("panel");
    CHECK(tree && tabs && recent && panel && tree->model()->rowCount() == 3);
    auto file = [tree](int row, bool twice = false) {
        click(tree->viewport(), tree->visualRect(tree->model()->index(row, 0)).center(), twice);
    };
    file(1);
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "a.txt");
    const int width = window.editorAt(0)->width();
    const int height = window.editorAt(0)->height();
    key(window, Qt::Key_B, Qt::ControlModifier);
    CHECK(!tree->isVisible() && window.editorAt(0)->width() > width);
    key(window, Qt::Key_B, Qt::ControlModifier);
    CHECK(tree->isVisible() && window.editorAt(0)->width() == width);
    key(window, Qt::Key_J, Qt::ControlModifier);
    CHECK(panel->isVisible() && window.editorAt(0)->height() < height);
    key(window, Qt::Key_J, Qt::ControlModifier);
    CHECK(!panel->isVisible() && window.editorAt(0)->height() == height);
    file(2);
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "b.txt");
    file(0);
    CHECK(tree->model()->rowCount() == 4);
    file(1);
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "c.txt");
    click(tabs, tabs->tabRect(0).center(), true);
    file(2, true);
    // Antes del primer repintado Wayland aún puede faltar la medida de las filas.
    window.editorAt(0)->restoreScroll({50, 90, 7});
    CHECK(window.editorAt(0)->scrollPosition().row == 90);
    CHECK(window.editorAt(0)->scrollPosition().clipped == 7);
    CHECK(window.editorAt(0)->horizontalScrollBar()->value() == 50);
    file(3, true);
    CHECK(tabs->count() == 3 && tabs->tabText(1) == "a.txt" && tabs->tabText(2) == "b.txt");
#ifdef Q_OS_MACOS
    const auto next = Qt::Key_Right, previous = Qt::Key_Left;
    const auto navigation = Qt::ControlModifier | Qt::AltModifier;
#else
    const auto next = Qt::Key_PageDown, previous = Qt::Key_PageUp;
    const auto navigation = Qt::ControlModifier;
#endif
    for (const auto &[left, right] : {std::pair{Qt::Key_BracketLeft, Qt::Key_BracketRight},
                                     std::pair{Qt::Key_BraceLeft, Qt::Key_BraceRight}}) {
        key(window, left, Qt::ControlModifier | Qt::ShiftModifier);
#ifdef Q_OS_MACOS
        CHECK(tabs->currentIndex() == 1);
#else
        CHECK(tabs->currentIndex() == 2);
#endif
        key(window, right, Qt::ControlModifier | Qt::ShiftModifier);
        CHECK(tabs->currentIndex() == 2 && !recent->isVisible());
    }
    key(window, next, navigation);
    CHECK(tabs->currentIndex() == 0 && !recent->isVisible());
    key(window, Qt::Key_K, Qt::ControlModifier);
    key(window, previous, navigation);
    CHECK(tabs->currentIndex() == 2);
    key(window, previous, navigation);
    CHECK(tabs->currentIndex() == 1 && window.editorAt(0)->scrollPosition().row == 90);
    key(window, Qt::Key_K, Qt::ControlModifier);
    key(window, next, navigation);
    CHECK(tabs->currentIndex() == 2 && window.focusWidget() == window.editorAt(0));
#ifdef Q_OS_MACOS
    const auto ctrl = Qt::MetaModifier;
    const auto release = Qt::Key_Meta;
#else
    const auto ctrl = Qt::ControlModifier;
    const auto release = Qt::Key_Control;
#endif
#ifdef Q_OS_MACOS
    // Cocoa solo entrega Ctrl+Tab como atajo. El editor no debe reservarlo.
    QKeyEvent offered(QEvent::ShortcutOverride, Qt::Key_Tab, ctrl);
    offered.ignore();
    QCoreApplication::sendEvent(window.focusWidget(), &offered);
    CHECK(!offered.isAccepted());
    const auto shortcuts = window.findChildren<QShortcut *>(Qt::FindDirectChildrenOnly);
    const auto cycle = std::find_if(shortcuts.begin(), shortcuts.end(), [](const auto *shortcut) {
        return shortcut->key() == QKeySequence(QKeyCombination(Qt::MetaModifier, Qt::Key_Tab));
    });
    CHECK(cycle != shortcuts.end());
    emit (*cycle)->activated();
    CHECK(recent->currentRow() == 1);
    key(window, Qt::Key_Backtab, ctrl | Qt::ShiftModifier);
    CHECK(recent->currentRow() == 0 && (*cycle)->isEnabled());
    key(window, Qt::Key_Tab, ctrl);
#else
    key(window, Qt::Key_Tab, ctrl);
#endif
    CHECK(tabs->currentIndex() == 2 && recent->isVisible() && recent->count() == 3);
    CHECK(recent->currentRow() == 1 && recent->currentItem()->text().contains("a.txt"));
    const QPersistentModelIndex original(recent->currentIndex());
    CHECK(original.data(Qt::AccessibleTextRole).toString() == "a.txt");
    CHECK(recentActions(window, recent, tabs, original, ctrl, release) == 0);
    auto *close = tabs->tabButton(2, QTabBar::RightSide);
    CHECK(close);
    // La tercera pestaña está inactiva. Desplazar la barra antes de pulsar su cierre.
    const auto visible = [=] { return tabs->childAt(close->geometry().center()) == close; };
    for (auto *arrow : tabs->findChildren<QToolButton *>(Qt::FindDirectChildrenOnly)) {
        for (int i = 0; i < tabs->count() && !visible() && arrow->isVisible()
                        && arrow->arrowType() == Qt::RightArrow; ++i)
            arrow->click();
    }
    CHECK(visible() && tabs->currentIndex() == 1);
    click(close, close->rect().center());
    CHECK(tabs->count() == 2);
    key(window, Qt::Key_Tab, ctrl);
    auto *remove = recent->findChild<QToolButton *>("closeRecent");
    CHECK(!original.isValid());
    const QPersistentModelIndex closing(recent->currentIndex());
    CHECK(closing.data(Qt::AccessibleTextRole).toString() == QDir::toNativeSeparators("src/c.txt"));
    CHECK(remove && remove->isVisible() && remove->accessibleName().contains(QDir::toNativeSeparators("src/c.txt")));
    CHECK(recent->visualItemRect(recent->currentItem()).contains(remove->geometry().center()));
    click(remove, remove->rect().center());
    key(window, release, {}, QEvent::KeyRelease);
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "a.txt");
    CHECK(!closing.isValid());
    CHECK(recent->isVisible() && recent->count() == 1 && recent->currentRow() == -1);
    key(window, Qt::Key_Tab, ctrl);
    CHECK(recent->currentRow() == 0);
    key(window, Qt::Key_Return, ctrl);
    CHECK(!recent->isVisible());
    key(window, release, {}, QEvent::KeyRelease);
    CHECK(window.close());
    return 0;
}
