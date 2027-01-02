#include "editor.h"
#include "window.h"
#include <QAbstractScrollArea>
#include <QAccessible>
#include <QInputMethodEvent>
#include <QHoverEvent>
#include <QImage>
#include <QKeyEvent>
#include <QPointer>
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QScrollBar>
#include <QStatusBar>
#include <QTemporaryDir>
#include <QThread>
#include <QMouseEvent>
#include <QTabBar>
#include <QToolButton>
#include <algorithm>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

// Un lector puede conservar la interfaz de texto después de cambiar de pestaña.
// La referencia a la vista previa nunca debe actuar sobre la que tomó su lugar.
static int switchTabs(const QTemporaryDir &dir) {
    const auto first = dir.filePath("primera.txt");
    const auto second = dir.filePath("segunda.txt");
    for (const auto &path : {first, second}) {
        QFile file(path);
        CHECK(file.open(QIODevice::WriteOnly));
        CHECK(file.write(path == first ? "uno" : "dos") == 3);
    }

    Window window;
    window.show();
    CHECK(window.openFile(first));
    QApplication::processEvents();
    QPointer<Editor> previous = window.editorAt(0);
    auto *iface = QAccessible::queryAccessibleInterface(previous);
    CHECK(iface && iface->textInterface() && iface->editableTextInterface());
    auto *text = iface->textInterface();
    auto *editable = iface->editableTextInterface();
    CHECK(text->text(0, -1) == "uno");
    CHECK(window.openFile(second));
    CHECK(previous && !previous->isVisible() && !previous->isEnabled() && !previous->activeView());
    CHECK(iface->state().invisible && !iface->state().editable);
    CHECK(!iface->textInterface() && !iface->editableTextInterface());
    CHECK(text->characterCount() == 0 && text->text(0, 3).isEmpty());
    int start = 0, end = 0;
    CHECK(text->textAtOffset(-2, QAccessible::ParagraphBoundary, &start, &end).isEmpty());
    CHECK(start == -1 && end == -1);
    CHECK(text->characterRect(0).isEmpty() && text->offsetAtPoint(QPoint()) == -1);
    CHECK(!previous->inputMethodQuery(Qt::ImSurroundingText).isValid());
    editable->replaceText(0, 3, "error");
    text->setSelection(0, 0, 2);
    QKeyEvent key(QEvent::KeyPress, Qt::Key_X, Qt::NoModifier, "x");
    QApplication::sendEvent(previous, &key);
    QInputMethodEvent ime;
    ime.setCommitString("y");
    QApplication::sendEvent(previous, &ime);
    auto *current = window.editorAt(0);
    CHECK(window.focusWidget() == current && current != previous);
    CHECK(QAccessible::queryAccessibleInterface(current)->textInterface()->text(0, -1) == "dos");

    const bool reader = QAccessible::isActive();
    QPointer<Editor> secondView = current;
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(bool(previous) == reader);
    CHECK(window.openFile(first));
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    if (reader) {
        CHECK(previous && previous == window.editorAt(0));
        CHECK(previous->isVisible() && previous->isEnabled() && previous->activeView());
        CHECK(QAccessible::queryAccessibleInterface(previous) == iface);
        CHECK(iface->textInterface() == text && iface->editableTextInterface() == editable);
    }
    auto *restored = QAccessible::queryAccessibleInterface(window.editorAt(0))->textInterface();
    CHECK(restored->text(0, -1) == "uno" && restored->selectionCount() == 0);
    CHECK(bool(secondView) == reader);
    // La primera y la segunda conservan su identidad entre ocho vistas.
    for (int i = 3; i <= 8; ++i) {
        window.command("workbench.action.files.newUntitledFile");
        QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
        CHECK(bool(secondView) == reader && bool(previous) == reader);
    }
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 8);
    if (reader) {
        CHECK(!previous->isVisible() && !secondView->isEnabled());
        CHECK(!iface->textInterface() && text->characterCount() == 0);
        editable->replaceText(0, 3, "error");
    }
    // Reactivar la segunda la protege del descarte al añadir la novena.
    CHECK(window.openFile(second));
    if (reader)
        CHECK(window.editorAt(0) == secondView);
    window.command("workbench.action.files.newUntitledFile");
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(tabs->count() == 9 && !previous && bool(secondView) == reader);
    CHECK(window.openFile(first));
    CHECK(QAccessible::queryAccessibleInterface(window.editorAt(0))->textInterface()->text(0, -1) == "uno");
    CHECK(window.openFile(second));
    CHECK(QAccessible::queryAccessibleInterface(window.editorAt(0))->textInterface()->text(0, -1) == "dos");
    CHECK(window.close());
    return 0;
}

static int insertAfterActive(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openFile(dir.filePath("primera.txt")));
    CHECK(window.openFile(dir.filePath("segunda.txt")));
    window.show();
    QApplication::processEvents();
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2);
    auto *bar = QAccessible::queryAccessibleInterface(tabs);
    CHECK(bar && bar->selectionInterface());
    auto *second = bar->child(1);
    const auto token = window.editorAt(0)->token();
    QPointer<QWidget> close = tabs->tabButton(1, QTabBar::RightSide);
    CHECK(second && close && bar->selectionInterface()->select(bar->child(0)));
    window.command("workbench.action.files.newUntitledFile");
    CHECK(tabs->count() == 3 && tabs->currentIndex() == 1);
    CHECK(tabs->tabText(1) == "Untitled-1" && tabs->tabText(2) == "segunda.txt");
    CHECK(bar->child(2) == second && bar->indexOfChild(second) == 2);
    CHECK(close && tabs->tabButton(2, QTabBar::RightSide) == close);
    CHECK(bar->selectionInterface()->select(second) && window.editorAt(0)->token() == token);
    auto *button = QAccessible::queryAccessibleInterface(close);
    CHECK(button && button->actionInterface());
    button->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    CHECK(tabs->count() == 2 && tabs->tabText(1) == "Untitled-1");
    CHECK(window.editorAt(0)->token() != token && window.focusWidget() == window.editorAt(0));
    CHECK(window.close());
    return 0;
}

static int tabHover(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openFile(dir.filePath("primera.txt")));
    CHECK(window.openFile(dir.filePath("segunda.txt")));
    window.show();
    QApplication::processEvents();
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2 && tabs->currentIndex() == 1);
    auto *button = tabs->tabButton(0, QTabBar::RightSide);
    CHECK(button && button->isVisible() && tabs->rect().contains(button->geometry()));
    // La marca de cambios y la × comparten el área de clic, también
    // en la pestaña inactiva cuando se pasa el puntero sobre ella.
    for (int i = 0; i < tabs->count(); ++i) {
        auto *close = tabs->tabButton(i, QTabBar::RightSide);
        const auto tab = tabs->tabRect(i);
        CHECK(close && close->size() == QSize(20, 20));
        CHECK(close->geometry().center().y() == tab.center().y());
        CHECK(tab.right() - close->geometry().right() == 5);
        CHECK(tabs->childAt(close->geometry().topRight()) == close);
    }
    auto *editor = window.editorAt(0);
    auto *focus = window.focusWidget();
    const auto label = tabs->tabRect(0).center();
    CHECK(!button->geometry().contains(label));
    auto hover = [tabs](QEvent::Type type, QPoint point) {
        QHoverEvent event(type, point, tabs->mapToGlobal(point), QPointF(-1, -1));
        QApplication::sendEvent(tabs, &event);
    };
    auto hasInk = [tabs, button] {
        const auto image = tabs->grab(button->geometry()).toImage();
        for (int y = 0; y < image.height(); ++y)
            for (int x = 0; x < image.width(); ++x)
                if (image.pixelColor(x, y).lightness() > 100)
                    return true;
        return false;
    };
    hover(QEvent::HoverLeave, {-1, -1});
    CHECK(!hasInk());
    hover(QEvent::HoverEnter, label);
    CHECK(hasInk());
    hover(QEvent::HoverMove, tabs->tabRect(1).center());
    CHECK(!hasInk());
    hover(QEvent::HoverMove, label);
    CHECK(hasInk());
    hover(QEvent::HoverLeave, {-1, -1});
    CHECK(!hasInk());
    CHECK(tabs->currentIndex() == 1 && window.editorAt(0) == editor && window.focusWidget() == focus);
    CHECK(window.close());
    return 0;
}

static void middle(QWidget *widget, QPoint pos, QEvent::Type type) {
    const auto held = type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::MiddleButton;
    QMouseEvent event(type, pos, widget->mapToGlobal(pos), Qt::MiddleButton, held, {});
    QApplication::sendEvent(widget, &event);
}

static bool hitsArrow(QTabBar *tabs, QAccessibleInterface *bar, QToolButton *arrow, QPoint screen) {
    auto *expected = QAccessible::queryAccessibleInterface(arrow);
    auto *actual = bar->childAt(screen.x(), screen.y());
    if (expected && actual == expected)
        return true;

    // Las anotaciones de CTest deben distinguir el desplazamiento de la
    // geometría, la identidad del control y la ausencia de interfaz nativa.
    const auto back = tabs->mapFromGlobal(screen);
    const auto box = arrow->geometry();
    const auto *hit = actual ? actual->object() : nullptr;
    std::fprintf(stderr,
        "Fallo en %d: %s rect=(%d,%d %dx%d) barra=%dx%d local=(%d,%d) interfaz=%d "
        "padre=%d visible=%d destino=%s nombre=%s mismo=%d\n",
        __LINE__, qPrintable(arrow->objectName()), box.x(), box.y(), box.width(), box.height(),
        tabs->width(), tabs->height(), back.x(), back.y(), int(expected != nullptr),
        int(arrow->parentWidget() == tabs), int(arrow->isVisibleTo(tabs)),
        hit ? hit->metaObject()->className() : "-", hit ? qPrintable(hit->objectName()) : "-",
        int(hit == arrow));
    return false;
}

static int overflowingTabs(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openFile(dir.filePath("primera.txt")));
    CHECK(window.openFile(dir.filePath("segunda.txt")));
    window.show();
    QApplication::processEvents();
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2);
    auto *bar = QAccessible::queryAccessibleInterface(tabs);
    CHECK(bar && bar->selectionInterface());
    auto *second = bar->child(1);
    CHECK(second && bar->selectionInterface()->select(bar->child(0)));
    const int width = tabs->tabRect(0).width() + tabs->tabRect(1).width() / 2;
    tabs->setFixedWidth(width);
    QApplication::processEvents();
    const auto partial = tabs->tabRect(1);
    const auto start = QPoint(partial.left() + 1, partial.center().y());
    const auto outside = QPoint(width + 1, start.y());
    CHECK(tabs->rect().contains(start) && partial.contains(outside));
    auto *editor = window.editorAt(0);
    middle(tabs, start, QEvent::MouseButtonPress);
    middle(tabs, outside, QEvent::MouseButtonRelease);
    CHECK(tabs->count() == 2 && window.editorAt(0) == editor);
    const auto global = tabs->mapToGlobal(outside);
    CHECK(!bar->childAt(global.x(), global.y()));
    auto *close = tabs->tabButton(1, QTabBar::RightSide);
    auto *action = QAccessible::queryAccessibleInterface(close);
    CHECK(action && action->state().offscreen && action->rect().isEmpty());
    CHECK(action->actionInterface());
    action->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    CHECK(tabs->count() == 2 && window.editorAt(0) == editor);
    CHECK(!second->state().offscreen);
    QRect previousArrow;
    int arrows = 0;
    for (auto *arrow : tabs->findChildren<QToolButton *>()) {
        if (!arrow->isVisible() || arrow->arrowType() == Qt::NoArrow)
            continue;
        ++arrows;
        const auto box = arrow->geometry();
        CHECK(!box.isEmpty() && tabs->rect().contains(box));
        CHECK(!previousArrow.intersects(box));
        previousArrow = box;
        const auto point = box.center();
        const auto screen = tabs->mapToGlobal(point);
        CHECK(!second->rect().contains(screen));
        CHECK(hitsArrow(tabs, bar, arrow, screen));
        // Un cierre recortado puede ocupar el mismo punto que una flecha
        // aunque ni se dibuje ni acepte el clic en ese punto.
        const auto original = close->pos();
        close->move(point - close->rect().center());
        close->raise();
        CHECK(!action->rect().contains(screen));
        CHECK(hitsArrow(tabs, bar, arrow, screen));
        close->move(original);
        arrow->raise();
        middle(tabs, start, QEvent::MouseButtonPress);
        middle(tabs, point, QEvent::MouseButtonRelease);
        CHECK(tabs->count() == 2 && window.editorAt(0) == editor);
    }
    CHECK(arrows == 2);
    CHECK(bar->selectionInterface()->select(second));
    QApplication::processEvents();
    CHECK(!action->state().offscreen && !action->rect().isEmpty());
    CHECK(action->rect().contains(close->mapToGlobal(close->rect().center())));
    // Si las dos flechas ocupan la barra entera no hay pestaña que pulsar.
    tabs->setFixedWidth(1);
    QApplication::processEvents();
    CHECK(second->state().offscreen && second->rect().isEmpty());
    CHECK(action->state().offscreen && action->rect().isEmpty());
    tabs->setFixedWidth(width * 2);
    QApplication::processEvents();
    CHECK(!second->state().offscreen && !action->state().offscreen);
    action->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "primera.txt");
    CHECK(window.close());
    return 0;
}

static int middleClose(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openFile(dir.filePath("primera.txt")));
    CHECK(window.openFile(dir.filePath("segunda.txt")));
    window.show();
    QApplication::processEvents();
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2 && tabs->currentIndex() == 1);
    const auto first = tabs->tabRect(0).center();
    auto *editor = window.editorAt(0);
    middle(tabs, first, QEvent::MouseButtonPress);
    CHECK(window.editorAt(0) == editor && tabs->currentIndex() == 1);
    middle(tabs, tabs->tabRect(1).center(), QEvent::MouseButtonRelease);
    CHECK(tabs->count() == 2 && window.editorAt(0) == editor);
    middle(tabs, first, QEvent::MouseButtonPress);
    middle(tabs, first, QEvent::MouseButtonRelease);
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "segunda.txt");
    CHECK(window.editorAt(0) == editor && window.focusWidget() == editor);

    // La pestaña bajo el puntero puede cambiar antes de soltar el botón.
    CHECK(window.openFile(dir.filePath("primera.txt")));
    middle(tabs, first, QEvent::MouseButtonPress);
    auto *close = qobject_cast<QToolButton *>(tabs->tabButton(0, QTabBar::RightSide));
    CHECK(close);
    close->click();
    middle(tabs, first, QEvent::MouseButtonRelease);
    CHECK(tabs->count() == 1 && tabs->tabText(0) == "primera.txt");
    CHECK(window.close());
    return 0;
}

// El desplazamiento pertenece a la vista. Duplicarlo una vez incluso
// cuando la selección está fuera de pantalla y el foco está en otro grupo.
static int splitViewport(const QTemporaryDir &dir) {
    QFile file(dir.filePath("split.txt"));
    const auto bytes = (QByteArray("café ") + QByteArray(240, 'z') + "\r\n").repeated(200);
    CHECK(file.open(QIODevice::WriteOnly) && file.write(bytes) == bytes.size());
    file.close();
    Window window;
    CHECK(window.openFile(file.fileName()));
    window.show();
    QApplication::processEvents();
    auto *first = window.editorAt(0);
    auto *selection = QAccessible::queryAccessibleInterface(first)->textInterface();
    CHECK(selection);
    selection->setSelection(0, 0, 4);
    first->restoreScroll({121, 48, 7});
    const auto aligned = [](Editor *pane) {
        const auto pos = pane->scrollPosition();
        return pos.left == 121 && pos.row == 48 && pos.clipped == 7;
    };
    CHECK(aligned(first));
    QKeyEvent split(QEvent::KeyPress, Qt::Key_Backslash, Qt::ControlModifier);
    QApplication::sendEvent(first, &split);
    QApplication::processEvents();
    CHECK(window.groupCount() == 2);
    auto *right = window.editorAt(1);
    CHECK(aligned(first) && aligned(right) && window.focusWidget() == right);
    right->restoreScroll({0, 3, 0});
    CHECK(aligned(first) && right->scrollPosition().row == 3);
    QToolButton *button = nullptr;
    for (auto *item : first->parentWidget()->findChildren<QToolButton *>()) {
        if (item->accessibleName() == "Dividir el editor")
            button = item;
    }
    CHECK(button && button->isVisible());
    button->click();
    QApplication::processEvents();
    CHECK(window.groupCount() == 3 && window.editorAt(2) == right);
    auto *middle = window.editorAt(1);
    CHECK(window.focusWidget() == middle && aligned(middle) && aligned(first));
    CHECK(right->scrollPosition().row == 3 && right->scrollPosition().left == 0);
    auto *copy = QAccessible::queryAccessibleInterface(middle)->textInterface();
    CHECK(copy && copy->selectionCount() == 1 && copy->cursorPosition() == 4);
    copy->setCursorPosition(0);
    CHECK(selection->selectionCount() == 1 && aligned(first));
    CHECK(window.close() && file.open(QIODevice::ReadOnly) && file.readAll() == bytes);
    return 0;
}

static int retiredGroup(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openFile(dir.filePath("primera.txt")));
    window.show();
    window.command("workbench.action.splitEditor");
    QApplication::processEvents();
    CHECK(window.groupCount() == 2);
    QPointer<Editor> second = window.editorAt(1);
    const auto token = second->token();
    const auto name = second->accessibleName();
    auto *iface = QAccessible::queryAccessibleInterface(second);
    CHECK(iface && iface->textInterface() && iface->editableTextInterface());
    auto *edit = iface->editableTextInterface();
    auto *tabs = second->parentWidget()->findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 1);
    QPointer<QToolButton> split;
    for (auto *button : second->parentWidget()->findChildren<QToolButton *>()) {
        if (button->accessibleName() == "Dividir el editor")
            split = button;
    }
    CHECK(split && split->isVisible());
    window.tab(token, vrs::TabAction::Close);
    CHECK(window.groupCount() == 1);
    auto *first = window.editorAt(0);
    CHECK(second && !second->isVisible() && !second->isEnabled());
    CHECK(!iface->textInterface() && !iface->editableTextInterface() && tabs->count() == 0);
    // Una señal emitida antes de cerrar puede llegar con el botón ya deshabilitado.
    split->clicked(false);
    tabs->tabCloseRequested(0);
    edit->insertText(0, "tarde");
    CHECK(window.groupCount() == 1 && window.editorAt(0) == first);
    CHECK(window.focusWidget() == first && !window.windowTitle().contains("●"));
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(bool(second) == QAccessible::isActive());
    window.command("workbench.action.splitEditor");
    CHECK(window.groupCount() == 2 && window.editorAt(1)->token() != token);
    window.tab(window.editorAt(1)->token(), vrs::TabAction::Close);
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(window.groupCount() == 1 && bool(second) == QAccessible::isActive());
    if (second) {
        CHECK(second->accessibleName() == name && !name.isEmpty());
        CHECK(second->window() != &window && !second->window()->isVisible());
        CHECK(!iface->textInterface() && !iface->editableTextInterface());
        QPointer<Editor> last;
        // El cierre número 16 expulsa la primera identidad, aun en una ráfaga.
        for (int i = 2; i < 16; ++i) {
            window.command("workbench.action.splitEditor");
            CHECK(window.groupCount() == 2);
            last = window.editorAt(1);
            window.tab(last->token(), vrs::TabAction::Close);
            QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
        }
        CHECK(!second && last);
        QElapsedTimer elapsed;
        elapsed.start();
        while (last && elapsed.elapsed() < 7000) {
            QApplication::processEvents();
            QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
            QThread::msleep(10);
        }
        CHECK(!last);
    }
    CHECK(!split && !second && window.groupCount() == 1 && window.close());
    return 0;
}

// El área de texto debe cubrir el fondo por sí misma, incluso sin documento.
static bool opaqueViewport(Editor *editor) {
    auto *area = editor->viewport();
    if (!area->testAttribute(Qt::WA_OpaquePaintEvent) || area->size().isEmpty())
        return false;
    QImage image(area->size(), QImage::Format_ARGB32_Premultiplied);
    image.fill(Qt::transparent);
    area->render(&image, QPoint(), QRegion(), QWidget::RenderFlags{});
    for (int y = 0; y < image.height(); ++y)
        for (int x = 0; x < image.width(); ++x)
            if (qAlpha(image.pixel(x, y)) != 255)
                return false;
    return true;
}

static int initialView(const QTemporaryDir &dir) {
    Window window;
    CHECK(window.openProject(dir.path()));
    window.show();
    QApplication::processEvents();
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && !tabs->isVisible() && tabs->count() == 0);
    auto *bar = QAccessible::queryAccessibleInterface(tabs);
    CHECK(bar && bar->selectionInterface() && bar->selectionInterface()->selectedItemCount() == 0);
    auto *empty = window.editorAt(0);
    CHECK(empty && window.focusWidget() == empty && !empty->accessibleName().contains("Untitled"));
    for (auto *button : tabs->findChildren<QToolButton *>())
        CHECK(!button->accessibleName().contains("Untitled"));

    CHECK(opaqueViewport(empty));

    // Un nuevo documento explícito sí tiene pestaña, aunque todavía mida cero bytes.
    window.command("workbench.action.files.newUntitledFile");
    CHECK(window.editorAt(0) == empty && tabs->isVisible() && tabs->count() == 1);
    CHECK(tabs->tabText(0) == "Untitled-1" && bar->selectionInterface()->selectedItemCount() == 1);
    auto *close = tabs->tabButton(0, QTabBar::RightSide);
    CHECK(close && close->accessibleName() == "Cerrar Untitled-1");
    window.command("workbench.action.closeActiveEditor");
    CHECK(tabs->count() == 0 && !tabs->isVisible() && bar->selectionInterface()->selectedItemCount() == 0);
    CHECK(!window.editorAt(0)->accessibleName().contains("Untitled"));
    CHECK(window.close());

    Window direct;
    CHECK(direct.openFile(dir.filePath("primera.txt")));
    direct.show();
    CHECK(direct.editorAt(0) && opaqueViewport(direct.editorAt(0)));
    for (auto *area : direct.findChildren<QAbstractScrollArea *>())
        CHECK(!area->objectName().startsWith("editor-") || area == direct.editorAt(0));
    CHECK(direct.windowTitle().contains("primera.txt") && direct.focusWidget() == direct.editorAt(0));
    CHECK(direct.close());

    Window fallback;
    CHECK(!fallback.openFile(dir.filePath("missing")));
    fallback.show();
    CHECK(fallback.statusBar()->currentMessage().contains("missing"));
    auto *editor = fallback.editorAt(0);
    CHECK(editor && fallback.focusWidget() == editor);
    const auto draft = editor->token();
    fallback.commit(draft, "uno");
    tabs = fallback.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 1 && tabs->tabText(0) == "Untitled-1");
    CHECK(fallback.openFile(dir.filePath("segunda.txt")) && tabs->count() == 2);
    CHECK(fallback.openFile(dir.filePath("primera.txt")) && tabs->count() == 3);
    fallback.tab(draft, vrs::TabAction::Focus);
    auto *restored = QAccessible::queryAccessibleInterface(fallback.editorAt(0));
    CHECK(restored && restored->textInterface() && restored->textInterface()->text(0, -1) == "uno");
    fallback.command("undo");
    CHECK(tabs->count() == 3 && restored->textInterface()->characterCount() == 0);
    int left = 0, right = 0;
    CHECK(restored->textInterface()->textAtOffset(-2, QAccessible::NoBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(restored->textInterface()->textAtOffset(0, QAccessible::LineBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(restored->textInterface()->textBeforeOffset(0, QAccessible::LineBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(restored->textInterface()->textAfterOffset(0, QAccessible::LineBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(restored->textInterface()->textAtOffset(0, QAccessible::CharBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(restored->textInterface()->textBeforeOffset(-1, QAccessible::CharBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(restored->textInterface()->textAfterOffset(0, QAccessible::CharBoundary, &left, &right).isEmpty());
    CHECK(left == -1 && right == -1);
    CHECK(fallback.close());
    return 0;
}

// Controlar el número de filas descubiertas sin depender de los plazos del temporizador.
static int indexPaints(const QTemporaryDir &dir) {
    const auto path = dir.filePath("filas.txt");
    QFile file(path);
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(QByteArray("a\n").repeated(12000)) == 24000);
    file.close();

    Window owner;
    auto session = vrs::session();
    const auto encoded = path.toUtf8();
    session->open_file(rust::Str(encoded.constData(), size_t(encoded.size())));
    auto panes = session->panes(false);
    auto &pane = panes.at(0);
    CHECK(pane.state.lines == 12001);
    Editor editor(owner, *session, pane.token);
    editor.resize(640, 240);
    // Aislar el área de texto de los repintados de la barra superpuesta.
    // La barra oculta conserva el rango y sigue permitiendo desplazarse.
    editor.setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    pane.state.lines = 1011;
    editor.sync(pane, false, false);
    editor.show();
    QApplication::processEvents();
    struct Observer final : QObject {
        bool painted = false;
        bool eventFilter(QObject *, QEvent *event) override {
            painted |= event->type() == QEvent::Paint;
            return false;
        }
    } observer;
    editor.viewport()->installEventFilter(&observer);
    const auto tick = [&](size_t lines) {
        observer.painted = false;
        pane.state.lines = lines;
        editor.sync(pane, false, true);
        QApplication::sendPostedEvents(nullptr, QEvent::UpdateRequest);
        return observer.painted;
    };
    // Una fuente de sustitución puede dar anchos distintos a 1000 y 2000.
    // Conservar los mismos dígitos y pares para probar el margen constante.
    auto *horizontal = editor.horizontalScrollBar();
    const auto width = horizontal->pageStep();
    const auto limit = editor.verticalScrollBar()->maximum();
    CHECK(!tick(1011));
    CHECK(!tick(1101));
    CHECK(horizontal->pageStep() == width && editor.verticalScrollBar()->maximum() > limit);
    // Usar el espacio disponible para comprobar también los cambios de un píxel.
    for (const size_t lines : {2000, 10111}) {
        const auto before = horizontal->pageStep();
        const auto painted = tick(lines);
        CHECK(painted == (horizontal->pageStep() != before));
    }
    editor.verticalScrollBar()->triggerAction(QAbstractSlider::SliderToMaximum);
    QApplication::processEvents();
    const auto row = editor.scrollPosition().row;
    CHECK(row > 0);
    const auto before = horizontal->pageStep();
    CHECK(tick(11011));
    CHECK(horizontal->pageStep() == before);
    CHECK(editor.scrollPosition().row == row);
    return 0;
}

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    if (app.platformName() == "offscreen")
        CHECK(indexPaints(dir) == 0);
    CHECK(switchTabs(dir) == 0);
    CHECK(initialView(dir) == 0);
    CHECK(insertAfterActive(dir) == 0);
    CHECK(tabHover(dir) == 0);
    CHECK(middleClose(dir) == 0);
    CHECK(overflowingTabs(dir) == 0);
    CHECK(retiredGroup(dir) == 0);
    CHECK(splitViewport(dir) == 0);
    const auto path = dir.filePath(QStringLiteral("edición-例.txt"));
    const auto line = QStringLiteral("é 👩🏽‍💻\r\n");
    const auto bytes = line.toUtf8().repeated(50000);
    QFile file(path);
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(bytes) == bytes.size());
    file.close();

    for (int i = 0; i < 6; ++i) {
        Window window;
        window.show();
        app.processEvents();
        CHECK(!window.openFile(dir.filePath("missing")));
        CHECK(window.statusBar()->currentMessage().count("missing") == 1);
        CHECK(window.openFile(path));
        CHECK(window.statusBar()->currentMessage().isEmpty());
        const auto start = window.progress();
        CHECK(start.bytes == size_t(bytes.size()));
        CHECK(start.indexed > 0 && start.indexed < start.bytes);
        // Sin volver al bucle de eventos, el movimiento local no debe
        // gastar otro lote de indexación por cada pulsación.
        auto *pane = window.editorAt(0);
        const auto moveCursor = [pane](Qt::Key code) {
            QKeyEvent key(QEvent::KeyPress, code, Qt::NoModifier);
            QApplication::sendEvent(pane, &key);
            return pane->cursor().column;
        };
        CHECK(moveCursor(Qt::Key_Right) == 2);
        CHECK(moveCursor(Qt::Key_End) == size_t(line.size() - 2));
        CHECK(moveCursor(Qt::Key_Home) == 0);
        CHECK(window.progress().indexed == start.indexed);
        auto *node = QAccessible::queryAccessibleInterface(window.editorAt(0));
        CHECK(node && node->textInterface());
        auto *reader = node->textInterface();
        int left = -1, right = -1;
        const int length = reader->characterCount();
        CHECK(reader->textAtOffset(-2, QAccessible::ParagraphBoundary, &left, &right) == line);
        CHECK(left == 0 && right == line.size());
        CHECK(reader->textBeforeOffset(-1, QAccessible::ParagraphBoundary, &left, &right) == line);
        CHECK(left == length - line.size() && right == length);
        CHECK(reader->textAtOffset(length - 1, QAccessible::LineBoundary, &left, &right) == line);
        CHECK(left == length - line.size() && right == length);
        CHECK(reader->textBeforeOffset(length, QAccessible::LineBoundary, &left, &right) == line);
        CHECK(left == length - line.size() && right == length);
        CHECK(reader->textAfterOffset(length - int(line.size()) - 1, QAccessible::LineBoundary,
                                      &left, &right) == line);
        CHECK(left == length - line.size() && right == length);
        CHECK(reader->textAfterOffset(length - 1, QAccessible::LineBoundary, &left, &right).isEmpty());
        CHECK(left == length && right == length);
        CHECK(reader->textAfterOffset(length, QAccessible::LineBoundary, &left, &right).isEmpty());
        CHECK(left == -1 && right == -1);
        CHECK(reader->textAtOffset(length - 1, QAccessible::CharBoundary, &left, &right) == "\r\n");
        CHECK(left == length - 2 && right == length);
        CHECK(reader->textBeforeOffset(length - 2, QAccessible::CharBoundary, &left, &right) == "👩🏽‍💻");
        CHECK(left == length - 9 && right == length - 2);
        CHECK(reader->textAfterOffset(length - int(line.size()) - 1, QAccessible::CharBoundary,
                                      &left, &right) == "e\u0301");
        CHECK(left == length - line.size() && right == left + 2);
        CHECK(reader->textAfterOffset(length - int(line.size()) - 1, QAccessible::WordBoundary,
                                      &left, &right) == "e\u0301");
        CHECK(left == length - line.size() && right == left + 2);
        CHECK(reader->textAtOffset(length - 2, QAccessible::SentenceBoundary, &left, &right) == line);
        CHECK(left == length - line.size() && right == length);
        CHECK(reader->textBeforeOffset(-1, QAccessible::SentenceBoundary, &left, &right) == line);
        CHECK(left == length - line.size() && right == length);
        CHECK(window.progress().indexed == start.indexed);
        window.resize(550, 350);
        app.processEvents();
        window.resize(1280, 800);
        app.processEvents();
        CHECK(!window.grab().isNull());
        if (i % 2 == 0) {
            QElapsedTimer deadline;
            deadline.start();
            while (window.progress().indexed < start.bytes && deadline.elapsed() < 5000) {
                if (i == 0) {
                    // La entrada continua tampoco debe posponer el temporizador.
                    CHECK(moveCursor(Qt::Key_Right) == 2);
                    CHECK(moveCursor(Qt::Key_Left) == 0);
                }
                app.processEvents();
                QThread::msleep(1);
            }
            CHECK(window.progress().indexed == start.bytes);
            CHECK(window.progress().lines == 50001);
            auto *editor = window.editorAt(0);
            CHECK(editor && editor->verticalScrollBar()->maximum() > 0);
            editor->verticalScrollBar()->triggerAction(QAbstractSlider::SliderToMaximum);
            app.processEvents();
        }
        CHECK(!window.openFile(dir.path()));
        CHECK(window.progress().bytes == start.bytes);
        CHECK(window.close());
    }
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == bytes);
    return 0;
}
