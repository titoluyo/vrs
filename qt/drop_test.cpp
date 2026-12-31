#include "editor.h"
#include "window.h"
#include <QApplication>
#include <QAccessible>
#include <QDragEnterEvent>
#include <QFile>
#include <QInputMethodEvent>
#include <QKeyEvent>
#include <QListView>
#include <QMimeData>
#include <QStatusBar>
#include <QTabBar>
#include <QTemporaryDir>
#include <QUrl>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
// El puente del sistema pregunta por la barra y el índice durante la
// notificación. Después de removeTab la vecina ya ocupa esa posición.
bool closeAndCheck(Editor *editor, QKeyEvent &key, QAccessibleInterface *tab, int index) {
    const bool active = QAccessible::isActive();
    const auto previous = QAccessible::installUpdateHandler([](QAccessibleEvent *event) {
        if (event->type() != QAccessible::ObjectDestroyed)
            return;
        auto *item = event->accessibleInterface();
        if (!item || item->role() != QAccessible::PageTab)
            return;
        auto *bar = item->parent();
        if (!bar || !bar->isValid() || bar->role() != QAccessible::PageTabList)
            return;
        const auto i = bar->indexOfChild(item);
        auto *selection = bar->selectionInterface();
        auto *actions = item->actionInterface();
        if (i >= 0 && bar->child(i) == item && item->state().disabled && item->state().invisible &&
            !item->state().selected && item->text(QAccessible::Name).isEmpty() &&
            actions && actions->actionNames().isEmpty() && selection &&
            selection->selectedItemCount() == 0 && selection->selectedItems().isEmpty() &&
            !selection->select(item))
            item->object()->setProperty("removedIndex", i);
    });
    QApplication::sendEvent(editor, &key);
    QAccessible::installUpdateHandler(previous);
    return !active || tab->object()->property("removedIndex") == QVariant(index);
}

Qt::DropAction drop(Window &window, int group, const QList<QUrl> &urls,
                    Qt::DropActions actions = Qt::CopyAction | Qt::MoveAction) {
    QMimeData payload;
    payload.setUrls(urls);
    auto *editor = window.editorAt(group);
    const auto pos = editor->mapTo(&window, editor->rect().center());
    QDragEnterEvent enter(pos, actions, &payload, Qt::LeftButton, Qt::ShiftModifier);
    QApplication::sendEvent(&window, &enter);
    if (!enter.isAccepted())
        return Qt::IgnoreAction;
    QDropEvent event(pos, actions, &payload, Qt::LeftButton, Qt::ShiftModifier);
    QApplication::sendEvent(&window, &event);
    QApplication::processEvents();
    return event.isAccepted() ? event.dropAction() : Qt::IgnoreAction;
}
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    const auto source = QUrl::fromLocalFile(dir.filePath(QStringLiteral("a\u0301 Uno 東京.txt")));
    const auto next = QUrl::fromLocalFile(dir.filePath("dos #1.txt"));
    const auto missing = QUrl::fromLocalFile(dir.filePath("missing.txt"));
    for (const auto &url : {source, next}) {
        QFile file(url.toLocalFile());
        CHECK(file.open(QIODevice::WriteOnly) && file.write("base\r\n") == 6);
    }
    Window window;
    window.show();
    app.processEvents();
    CHECK(drop(window, 0, {source}, Qt::MoveAction) == Qt::IgnoreAction);
    CHECK(drop(window, 0, {source, QUrl("https://example.invalid/file")}) == Qt::IgnoreAction);
    CHECK(drop(window, 0, {QUrl("file://other-host/data")}) == Qt::IgnoreAction);
    CHECK(drop(window, 0, {QUrl::fromLocalFile("relative.txt")}) == Qt::IgnoreAction);
    CHECK(window.progress().bytes == 0);
    CHECK(drop(window, 0, {source, missing, next}) == Qt::CopyAction);
    CHECK(window.statusBar()->currentMessage().contains("missing.txt"));
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2 && tabs->currentIndex() == 0);
    const auto label = QStringLiteral("á Uno 東京.txt");
    CHECK(tabs->tabText(0).normalized(QString::NormalizationForm_C) == label);
    CHECK(tabs->tabText(1) == "dos #1.txt");
    auto *bar = QAccessible::queryAccessibleInterface(tabs);
    CHECK(bar && bar->role() == QAccessible::PageTabList);
    auto *first = bar->child(0);
    auto *second = bar->child(1);
    CHECK(first && second && first->role() == QAccessible::PageTab);
    CHECK(first->state().selected && !first->state().focused);
    CHECK(!second->state().selected && !second->state().focused);
    auto *selection = bar->selectionInterface();
    CHECK(selection && selection->selectedItemCount() == 1 && selection->selectedItem(0) == first);
    CHECK(bar->indexOfChild(second) == 1 && first->parent() == bar);
    CHECK(first->text(QAccessible::Name) == window.editorAt(0)->accessibleName());
    CHECK(first->text(QAccessible::Name).normalized(QString::NormalizationForm_C) ==
          "Editor de texto " + label + ", grupo 0");
    CHECK(first->text(QAccessible::Help) == tabs->tabToolTip(0));
    CHECK(!second->rect().isEmpty());
    const auto center = second->rect().center();
    CHECK(bar->childAt(center.x(), center.y()) == second);
    const auto token = window.editorAt(0)->token();
    CHECK(second->actionInterface());
    // Al retirar una vista, Qt puede elegir un botón como siguiente destino.
    bool diverted = false;
    const auto focus = QObject::connect(&app, &QApplication::focusChanged,
        [&](QWidget *, QWidget *next) {
            if (next && next != window.editorAt(0))
                diverted = true;
        });
    second->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    CHECK(window.editorAt(0)->token() != token && window.windowTitle().startsWith("dos #1.txt"));
    CHECK(second->state().selected && !second->state().focused && !first->state().selected);
    CHECK(second->text(QAccessible::Name) == window.editorAt(0)->accessibleName());
    CHECK(selection->select(first) && window.editorAt(0)->token() == token);
    QObject::disconnect(focus);
    CHECK(!diverted && window.focusWidget() == window.editorAt(0));
    auto *editor = window.editorAt(0);
    window.commit(token, "z");
    CHECK(window.progress().bytes == 7);
    auto *close = tabs->tabButton(0, QTabBar::RightSide);
    CHECK(close && close->accessibleName().normalized(QString::NormalizationForm_C).contains(label));
    CHECK(!close->accessibleDescription().isEmpty());
    CHECK(first->text(QAccessible::Description) == close->accessibleDescription());
    auto *button = QAccessible::queryAccessibleInterface(close);
    CHECK(button && bar->indexOfChild(button) >= tabs->count());
    CHECK(bar->child(bar->indexOfChild(button)) == button && !selection->select(button));
    QInputMethodEvent composing("仮", {});
    QApplication::sendEvent(editor, &composing);
    CHECK(drop(window, 0, {next}) == Qt::IgnoreAction);
    QInputMethodEvent cancel;
    QApplication::sendEvent(editor, &cancel);
    CHECK(drop(window, 0, {next}) == Qt::CopyAction);
    CHECK(drop(window, 0, {source}) == Qt::CopyAction);
    CHECK(window.editorAt(0)->token() == token && tabs->count() == 2);
    CHECK(window.progress().bytes == 7 && window.windowTitle().startsWith("●"));
    CHECK(drop(window, 0, {QUrl::fromLocalFile(dir.path())}) == Qt::CopyAction);
    auto *tree = window.findChild<QListView *>("files");
    CHECK(tree && tree->model()->rowCount() == 2);
    window.command("workbench.action.splitEditor");
    CHECK(window.groupCount() == 2 && window.editorAt(1)->activeView());
    CHECK(drop(window, 0, {missing}) == Qt::IgnoreAction);
    CHECK(window.editorAt(1)->activeView());
    CHECK(drop(window, 0, {next}) == Qt::CopyAction);
    CHECK(window.editorAt(0)->activeView() && tabs->currentIndex() == 1);
    CHECK(drop(window, 1, {source}) == Qt::CopyAction && window.editorAt(1)->activeView());
    QKeyEvent save(QEvent::KeyPress, Qt::Key_S, Qt::ControlModifier);
    QApplication::sendEvent(window.editorAt(1), &save);
    CHECK(close->accessibleDescription().isEmpty());
    CHECK(first->text(QAccessible::Description).isEmpty());
    CHECK(selection->select(first) && window.editorAt(0)->activeView());
    const auto removedButton = QAccessible::uniqueId(button);
    auto *other = tabs->tabButton(1, QTabBar::RightSide);
    const auto otherButton = QAccessible::uniqueId(QAccessible::queryAccessibleInterface(other));
    const auto removed = QAccessible::uniqueId(first);
    const auto survivor = QAccessible::uniqueId(second);
    QKeyEvent closeTab(QEvent::KeyPress, Qt::Key_W, Qt::ControlModifier);
    if (app.arguments().contains("--require-accessibility"))
        CHECK(QAccessible::isActive());
    CHECK(closeAndCheck(window.editorAt(0), closeTab, first, 0));
    CHECK(tabs->count() == 1 && selection->selectedItem(0) == second);
    CHECK(bar->indexOfChild(second) == 0 && QAccessible::uniqueId(bar->child(0)) == survivor);
    auto *stale = QAccessible::accessibleInterface(removed);
    CHECK(stale && stale->isValid() && bar->indexOfChild(stale) == -1);
    CHECK(stale->state().disabled && stale->state().invisible && !stale->state().selected);
    CHECK(!stale->state().selectable && stale->rect().isEmpty());
    CHECK(stale->text(QAccessible::Name).isEmpty() && stale->text(QAccessible::Help).isEmpty());
    CHECK(stale->text(QAccessible::Description).isEmpty() && !selection->select(stale));
    CHECK(stale->actionInterface() && stale->actionInterface()->actionNames().isEmpty());
    stale->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    // Una acción del lector puede llegar tras el desplazamiento de la pestaña vecina.
    if (auto *stale = QAccessible::accessibleInterface(removedButton)) {
        CHECK(stale->state().disabled);
        auto *action = stale->actionInterface();
        if (action)
            action->doAction(QAccessibleActionInterface::pressAction());
    }
    CHECK(tabs->count() == 1 && window.groupCount() == 2);
    auto *remaining = QAccessible::queryAccessibleInterface(tabs->tabButton(0, QTabBar::RightSide));
    CHECK(remaining && QAccessible::uniqueId(remaining) == otherButton);
    CHECK(window.windowTitle().startsWith("dos #1.txt"));
    const bool reader = QAccessible::isActive();
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(bool(QAccessible::accessibleInterface(removed)) == reader);
    auto *oldClose = QAccessible::accessibleInterface(removedButton);
    CHECK(bool(oldClose) == reader);
    if (oldClose) {
        CHECK(oldClose->state().disabled && oldClose->state().invisible);
        CHECK(oldClose->text(QAccessible::Name).isEmpty());
        CHECK(oldClose->actionInterface() && oldClose->actionInterface()->actionNames().isEmpty());
        oldClose->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
        CHECK(tabs->count() == 1);
    }
    // La misma ruta puede volver a abrirse con otra identidad. Ni una acción
    // tardía ni la selección anterior deben pasar a la pestaña nueva.
    CHECK(drop(window, 0, {source}) == Qt::CopyAction);
    CHECK(tabs->count() == 2 && tabs->currentIndex() == 1);
    CHECK(QAccessible::uniqueId(bar->child(1)) != removed);
    CHECK(selection->select(second));
    if (auto *retired = QAccessible::accessibleInterface(removed))
        retired->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    CHECK(tabs->currentIndex() == 0 && selection->selectedItem(0) == second);
    CHECK(selection->select(bar->child(1)));
    CHECK(closeAndCheck(window.editorAt(0), closeTab, bar->child(1), 1));
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(!QAccessible::accessibleInterface(removed));
    CHECK(!QAccessible::accessibleInterface(removedButton));
    CHECK(tabs->count() == 1 && selection->selectedItem(0) == second);
    CHECK(window.close());
    QFile saved(source.toLocalFile());
    CHECK(saved.open(QIODevice::ReadOnly) && saved.readAll() == "zbase\r\n");
    QFile untouched(next.toLocalFile());
    CHECK(untouched.open(QIODevice::ReadOnly) && untouched.readAll() == "base\r\n");
    return 0;
}
