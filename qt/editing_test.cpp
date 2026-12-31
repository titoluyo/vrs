#include "window.h"
#include "editor.h"
#include <QApplication>
#include <QAccessible>
#include <QListWidget>
#include <QAbstractButton>
#include <QClipboard>
#include <QDir>
#include <QEventLoop>
#include <QMouseEvent>
#include <QFocusEvent>
#include <QStatusBar>
#include <QFile>
#include <QLineEdit>
#include <QKeyEvent>
#include <QKeySequence>
#include <QMessageBox>
#include <QMenuBar>
#include <QPointer>
#include <QScrollBar>
#include <QStyleOptionSlider>
#include <QSplitter>
#include <QTemporaryDir>
#include <QTimer>
#include <QTabBar>
#include <algorithm>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

static void press(Editor *editor, int key, Qt::KeyboardModifiers mods = {}, const QString &text = {}) {
    QKeyEvent event(QEvent::KeyPress, key, mods, text);
    QApplication::sendEvent(editor, &event);
    QApplication::processEvents();
}

// Una pulsación en la pista centra el control. El mismo gesto permite
// seguir arrastrándolo sin tener que soltar y volver a pulsar.
static int scrollTrack(QScrollBar *bar) {
    CHECK(bar->isVisible() && bar->maximum() > 0);
    const bool vertical = bar->orientation() == Qt::Vertical;
    const auto middle = bar->rect().center();
    const auto towardStart = middle - (vertical ? QPoint(0, bar->height() / 4)
                                               : QPoint(bar->width() / 4, 0));
    const auto send = [bar](QEvent::Type type, QPoint point) {
        const auto button = type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton;
        const auto buttons = type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton;
        QMouseEvent event(type, point, bar->mapToGlobal(point), button, buttons, {});
        QApplication::sendEvent(bar, &event);
    };
    const int start = bar->value();
    send(QEvent::MouseButtonPress, middle);
    const double fraction = double(bar->value()) / bar->maximum();
    send(QEvent::MouseMove, towardStart);
    send(QEvent::MouseButtonRelease, towardStart);
    CHECK(fraction > 0.46 && fraction < 0.54);
    CHECK(bar->value() > 0 && bar->value() < bar->maximum() / 3);
    QStyleOptionSlider option;
    option.initFrom(bar);
    option.orientation = bar->orientation();
    if (!vertical)
        option.state |= QStyle::State_Horizontal;
    option.minimum = bar->minimum();
    option.maximum = bar->maximum();
    option.pageStep = bar->pageStep();
    option.sliderPosition = bar->sliderPosition();
    const auto thumb = bar->style()->subControlRect(QStyle::CC_ScrollBar, &option,
                                                    QStyle::SC_ScrollBarSlider, bar);
    const auto error = thumb.center() - towardStart;
    CHECK(qAbs(vertical ? error.y() : error.x()) <= 1);
    bar->setValue(start);
    return 0;
}

// Consultar también el intervalo entre el cierre en Rust y deleteLater en Qt.
static int closeGroup(Window &window, Editor *closing, Editor *remaining) {
    auto *view = QAccessible::queryAccessibleInterface(closing);
    CHECK(view && view->state().editable && view->textInterface());
    auto *edit = view->editableTextInterface();
    CHECK(edit);
    bool diverted = false;
    const auto focus = QObject::connect(qApp, &QApplication::focusChanged,
        [&](QWidget *, QWidget *next) {
            if (next && next != remaining)
                diverted = true;
        });
    QKeyEvent close(QEvent::KeyPress, Qt::Key_W, Qt::ControlModifier);
    QApplication::sendEvent(closing, &close);
    QObject::disconnect(focus);
    CHECK(window.groupCount() == 1 && window.editorAt(0) == remaining);
    CHECK(!diverted && window.focusWidget() == remaining);
    const auto revision = window.progress().revision;
    const auto status = window.statusBar()->currentMessage();
    edit->insertText(0, QStringLiteral("late"));
    CHECK(window.progress().revision == revision);
    CHECK(window.statusBar()->currentMessage() == status);
    CHECK(!closing->activeView() && closing->isHidden());
    CHECK(!view->state().editable && !view->textInterface() && !view->editableTextInterface());
    QApplication::processEvents();
    CHECK(window.focusWidget() == remaining && remaining->activeView());
    return 0;
}

// Dos decisiones distintas para el mismo nombre, primero cancelar y luego guardar.
static int confirmPaths(const QTemporaryDir &dir) {
    Window window;
    CHECK(QDir(dir.path()).mkdir("uno") && QDir(dir.path()).mkdir("東京"));
#ifdef Q_OS_WIN
    const QString name = "a &b.txt";
#else
    const QString name = "<b> &copia.txt";
#endif
    QFile first(dir.filePath("uno/" + name));
    QFile second(dir.filePath("東京/" + name));
    for (auto *file : {&first, &second}) {
        CHECK(file->open(QIODevice::WriteOnly));
        CHECK(file->write("base\r\n") == 6);
        file->close();
        CHECK(window.openFile(file->fileName()));
        press(window.editorAt(0), Qt::Key_unknown, {}, file == &first ? "x" : "y");
    }
    window.show();
    QApplication::processEvents();
    auto *tabs = window.findChild<QTabBar *>();
    CHECK(tabs && tabs->count() == 2);
    auto *bar = QAccessible::queryAccessibleInterface(tabs);
    CHECK(bar && bar->child(0) && bar->child(1));
    for (int i = 0; i < 2; ++i) {
        const auto label = name + (i == 0 ? " uno" : " 東京");
        CHECK(bar->child(i)->text(QAccessible::Name) == "Editor de texto " + label + ", grupo 0");
        CHECK(QKeySequence::mnemonic(tabs->tabText(i)).isEmpty());
        CHECK(tabs->tabButton(i, QTabBar::RightSide)->accessibleName() == "Cerrar " + label);
    }
    CHECK(window.editorAt(0)->accessibleName().contains(name + " 東京"));
    QStringList questions, alerts;
    bool plain = true;
    QPointer<QMessageBox> previous, oldest;
    bool isolated = true;
    auto answer = [&](QMessageBox::StandardButton button) {
        auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget());
        if (!box)
            return;
        if (previous) {
            isolated &= previous != box && !previous->isVisible() && !previous->isEnabled();
            // El botón pertenece al diálogo anterior, incluso durante la siguiente pregunta.
            previous->button(QMessageBox::Save)->click();
            isolated &= QApplication::activeModalWidget() == box;
        }
        oldest = previous;
        previous = box;
        questions << QDir::fromNativeSeparators(box->text());
        auto *alert = QAccessible::queryAccessibleInterface(box);
        if (alert)
            alerts << QDir::fromNativeSeparators(alert->text(QAccessible::Name));
        plain &= box->textFormat() == Qt::PlainText;
#ifdef Q_OS_LINUX
        if (QAccessible::isActive()) {
            plain &= box->textInteractionFlags() == Qt::NoTextInteraction;
            const auto actions = box->actions();
            const auto copy = std::find_if(actions.begin(), actions.end(), [](const QAction *action) {
                return action->shortcut().matches(QKeySequence::Copy) == QKeySequence::ExactMatch;
            });
            plain &= copy != actions.end();
            if (copy != actions.end()) {
                (*copy)->trigger();
                const auto path = QDir::fromNativeSeparators(QApplication::clipboard()->text());
                plain &= path.endsWith("/" + name) && questions.last().contains(path);
            }
        }
#endif
        box->button(button)->click();
    };
    QTimer::singleShot(0, &window, [&] {
        answer(QMessageBox::Discard);
        QTimer::singleShot(0, &window, [&] { answer(QMessageBox::Cancel); });
    });
    CHECK(!window.close() && window.isVisible());
    CHECK(questions.size() == 2 && alerts.size() == 2);
    CHECK(alerts[0].contains("uno/" + name));
    CHECK(alerts[1].contains("東京/" + name));
    CHECK(questions[0].contains("uno/" + name));
    CHECK(questions[1].contains("東京/" + name));
    CHECK(plain && isolated);
    QApplication::sendPostedEvents(nullptr, QEvent::DeferredDelete);
    CHECK(!oldest && bool(previous) == QAccessible::isActive());
    if (previous)
        CHECK(!previous->isEnabled() && !previous->isVisible());
    CHECK(window.progress().bytes == 7);
    const auto cancelled = questions;
    questions.clear();
    QTimer::singleShot(0, &window, [&] {
        answer(QMessageBox::Save);
        QTimer::singleShot(0, &window, [&] { answer(QMessageBox::Discard); });
    });
    CHECK(window.close() && questions == cancelled && isolated);
    CHECK(first.open(QIODevice::ReadOnly) && first.readAll() == "xbase\r\n");
    CHECK(second.open(QIODevice::ReadOnly) && second.readAll() == "base\r\n");
    return 0;
}

static int selectWithMouse(const QTemporaryDir &dir) {
    QFile source(dir.filePath("mouse.txt"));
    const auto bytes = QByteArray("uno  café.foo_bar\r\nfin");
    CHECK(source.open(QIODevice::WriteOnly));
    CHECK(source.write(bytes) == bytes.size());
    source.close();
    Window sample;
    CHECK(sample.openFile(source.fileName()));
    sample.show();
    QApplication::processEvents();
    auto *editor = sample.editorAt(0);
    auto *view = editor->viewport();
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(text != nullptr);
    const auto send = [&](QEvent::Type type, int column, quint64 time) {
        const auto point = text->characterRect(column).center();
        const auto button = type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton;
        QMouseEvent event(type, view->mapFromGlobal(point), point, button, Qt::LeftButton, {});
        event.setTimestamp(time);
        QApplication::sendEvent(view, &event);
    };
    const auto selected = [&] {
        int a = -1, b = -1;
        text->selection(0, &a, &b);
        return a >= 0 ? text->text(a, b) : QString();
    };
    send(QEvent::MouseButtonDblClick, 6, 100);
    CHECK(selected() == QStringLiteral("café"));
    send(QEvent::MouseMove, 13, 200);
    CHECK(selected() == QStringLiteral("café.foo_bar") && text->cursorPosition() == 17);
    send(QEvent::MouseMove, 1, 300);
    CHECK(selected() == QStringLiteral("uno  café") && text->cursorPosition() == 0);
    send(QEvent::MouseButtonPress, 6, 10000);
    CHECK(text->selectionCount() == 0);
    send(QEvent::MouseButtonDblClick, 6, 10100);
    send(QEvent::MouseButtonPress, 6, 10150);
    CHECK(selected() == QStringLiteral("uno  café.foo_bar\r\n"));
    send(QEvent::MouseMove, 20, 10200);
    CHECK(selected().toUtf8() == bytes);
    send(QEvent::MouseButtonDblClick, 6, 20000);
    press(editor, Qt::Key_Right);
    send(QEvent::MouseButtonPress, 6, 20010);
    CHECK(text->selectionCount() == 0 && sample.progress().bytes == size_t(bytes.size()));

    const auto number = [&](QEvent::Type type, int offset, Qt::KeyboardModifiers modifiers = {}) {
        const auto cell = text->characterRect(offset);
        const QPoint point(text->characterRect(0).left() - 30, cell.center().y());
        const auto button = type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton;
        QMouseEvent event(type, view->mapFromGlobal(point), point, button, Qt::LeftButton, modifiers);
        QApplication::sendEvent(view, &event);
    };
    number(QEvent::MouseButtonPress, 0);
    CHECK(selected() == QStringLiteral("uno  café.foo_bar\r\n"));
    number(QEvent::MouseButtonDblClick, 0);
    CHECK(selected() == QStringLiteral("uno  café.foo_bar\r\n"));
    number(QEvent::MouseMove, 20);
    CHECK(selected().toUtf8() == bytes);
    number(QEvent::MouseButtonPress, 20);
    CHECK(selected() == QStringLiteral("fin"));
    number(QEvent::MouseMove, 0);
    CHECK(selected().toUtf8() == bytes && text->cursorPosition() == 0);
    number(QEvent::MouseButtonPress, 20, Qt::ShiftModifier);
    CHECK(selected() == QStringLiteral("fin"));
    press(editor, Qt::Key_Home, Qt::ControlModifier);
    press(editor, Qt::Key_Right);
    number(QEvent::MouseButtonPress, 20, Qt::ShiftModifier);
    CHECK(selected() == QStringLiteral("no  café.foo_bar\r\nfin"));
    number(QEvent::MouseMove, 0);
    CHECK(text->selectionCount() == 0 && text->cursorPosition() == 1);
    number(QEvent::MouseButtonPress, 0);
    press(editor, Qt::Key_Delete);
    CHECK(text->text(0, text->characterCount()) == QStringLiteral("fin"));
    press(editor, Qt::Key_Z, Qt::ControlModifier);
    CHECK(text->text(0, text->characterCount()).toUtf8() == bytes);
    CHECK(sample.close());
    return 0;
}

// Solo un movimiento por borde. La selección debe continuar sin eventos
// nuevos, conservar el ancla y detenerse aunque lleguen movimientos tardíos.
static int dragSelection(const QTemporaryDir &dir) {
    QFile source(dir.filePath("drag.txt"));
    const auto bytes = QByteArray("0123456789").repeated(90) + "\r\n" +
                       QByteArray("texto café 🌍\r\n").repeated(250);
    CHECK(source.open(QIODevice::WriteOnly) && source.write(bytes) == bytes.size());
    source.close();
    Window window;
    CHECK(window.openFile(source.fileName()));
    window.show();
    QApplication::processEvents();
    auto *editor = window.editorAt(0);
    auto *view = editor->viewport();
    auto *text = QAccessible::queryAccessibleInterface(editor)->textInterface();
    CHECK(text);
    const auto origin = view->mapFromGlobal(text->characterRect(0).topLeft()) + QPoint(0, 6);
    const QPoint below(origin.x(), view->height() + 36);
    const QPoint right(view->width() + 60, origin.y());
    const auto send = [view](QEvent::Type type, QPoint point) {
        const auto button = type == QEvent::MouseMove ? Qt::NoButton : Qt::LeftButton;
        const auto buttons = type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton;
        QMouseEvent event(type, point, view->mapToGlobal(point), button, buttons, {});
        QApplication::sendEvent(view, &event);
    };
    const auto wait = [](int ms) {
        QEventLoop loop;
        QTimer::singleShot(ms, &loop, &QEventLoop::quit);
        loop.exec();
    };
    const auto moved = [&](auto predicate) {
        for (int i = 0; i < 60 && !predicate(); ++i)
            wait(20);
        return predicate();
    };
    send(QEvent::MouseButtonPress, origin);
    send(QEvent::MouseMove, below);
    const auto edge = editor->cursor().row;
    CHECK(edge > 0 && moved([&] { return editor->cursor().row > edge + 3; }));
    int start = -1, end = -1;
    text->selection(0, &start, &end);
    CHECK(start == 0 && end == text->cursorPosition());
    send(QEvent::MouseMove, QPoint(origin.x(), -36));
    CHECK(moved([&] { return editor->scrollPosition().row == 0; }));
    send(QEvent::MouseMove, right);
    const auto column = editor->cursor().column;
    CHECK(column > 0 && moved([&] { return editor->cursor().column > column + 10; }));
    send(QEvent::MouseMove, QPoint(-60, origin.y()));
    CHECK(moved([&] { return editor->scrollPosition().left == 0; }));

    for (auto stop : {QEvent::MouseButtonRelease, QEvent::UngrabMouse, QEvent::FocusOut}) {
        send(QEvent::MouseButtonPress, origin);
        send(QEvent::MouseMove, below);
        if (stop == QEvent::MouseButtonRelease) {
            send(stop, below);
        } else if (stop == QEvent::FocusOut) {
            QFocusEvent event(stop);
            QApplication::sendEvent(editor, &event);
        } else {
            QEvent event(stop);
            QApplication::sendEvent(view, &event);
        }
        const auto cursor = text->cursorPosition();
        send(QEvent::MouseMove, right);
        wait(100);
        CHECK(text->cursorPosition() == cursor && editor->scrollPosition().row == 0);
        CHECK(editor->scrollPosition().left == 0);
    }
    CHECK(window.close() && source.open(QIODevice::ReadOnly) && source.readAll() == bytes);
    return 0;
}

int main(int argc, char **argv) {
    QApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication app(argc, argv);
    QTemporaryDir dir;
    CHECK(dir.isValid());
    CHECK(selectWithMouse(dir) == 0);
    CHECK(dragSelection(dir) == 0);
    CHECK(confirmPaths(dir) == 0);
    {
        QFile source(dir.filePath("indent.txt"));
        const auto original = QByteArray("    café 🌍\r\nfin");
        CHECK(source.open(QIODevice::WriteOnly));
        CHECK(source.write(original) == original.size());
        source.close();
        Window sample;
        CHECK(sample.openFile(source.fileName()));
        sample.show();
        app.processEvents();
        auto *pane = sample.editorAt(0);
        press(pane, Qt::Key_End);
        press(pane, Qt::Key_Return, {}, "\r");
        CHECK(pane->cursor().row == 1 && pane->cursor().column == 4);
        CHECK(sample.progress().bytes == size_t(original.size() + 6));
        press(pane, Qt::Key_Z, Qt::ControlModifier);
        CHECK(pane->cursor().row == 0 && sample.progress().bytes == size_t(original.size()));
        press(pane, Qt::Key_Home, Qt::ControlModifier);
        press(pane, Qt::Key_Return, Qt::ControlModifier, "\r");
        CHECK(pane->cursor().row == 1 && pane->cursor().column == 4);
        CHECK(sample.progress().bytes == size_t(original.size() + 6));
        press(pane, Qt::Key_Z, Qt::ControlModifier);
        CHECK(pane->cursor().row == 0 && pane->cursor().column == 0);
        press(pane, Qt::Key_Enter, Qt::ControlModifier | Qt::ShiftModifier | Qt::KeypadModifier, "\r");
        CHECK(pane->cursor().row == 0 && pane->cursor().column == 0);
        CHECK(sample.progress().bytes == size_t(original.size() + 2));
        press(pane, Qt::Key_Z, Qt::ControlModifier);
        CHECK(sample.progress().bytes == size_t(original.size()));
        CHECK(sample.close());
    }
    QFile file(dir.filePath("a.txt"));
    const auto bytes = QByteArray("café é 🌍\r\n").repeated(200);
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(bytes) == bytes.size());
    file.close();

    Window window;
    window.show();
    CHECK(window.openFile(file.fileName()));
    app.processEvents();
    CHECK(window.groupCount() == 1);
    auto *first = window.editorAt(0);
    // En macOS el modificador principal de Qt corresponde a Cmd.
    const auto primary = Qt::ControlModifier;
#ifdef Q_OS_MACOS
    const auto control = Qt::MetaModifier;
#else
    const auto control = Qt::ControlModifier;
#endif
    // Una pulsación debe conservar el bloque y crear un solo paso del historial.
    press(first, Qt::Key_A, primary);
    press(first, Qt::Key_Tab, {}, "\t");
    CHECK(window.progress().bytes == size_t(bytes.size() + 4 * 200));
    press(first, Qt::Key_Backtab, Qt::ShiftModifier);
    CHECK(window.progress().bytes == size_t(bytes.size()));
    press(first, Qt::Key_Z, primary);
    CHECK(window.progress().bytes == size_t(bytes.size() + 4 * 200));
    press(first, Qt::Key_Z, primary);
    CHECK(window.progress().bytes == size_t(bytes.size()));
    press(first, Qt::Key_Home, primary);
    press(first, Qt::Key_Backslash, primary);
    CHECK(window.groupCount() == 2);
    auto *second = window.editorAt(1);
    CHECK(first->token() != second->token());
    // El cambio interior debe llegar a las dos vistas con cursores distintos.
    press(second, Qt::Key_Down);
    press(second, Qt::Key_Down);
    CHECK(second->cursor().row == 2 && first->cursor().row == 0);
    const auto revisionBeforeScroll = window.progress().revision;
    auto *focused = window.focusWidget();
    CHECK(scrollTrack(second->verticalScrollBar()) == 0);
    CHECK(window.focusWidget() == focused && window.progress().revision == revisionBeforeScroll);
    CHECK(first->scrollPosition().row == 0 && second->cursor().row == 2);
    // En Wayland, la ventana puede recordar el editor antes de recibir el
    // foco del compositor. Esperar al cursor visible antes de comparar píxeles.
    CHECK(window.focusWidget() == second);
    if (app.platformName().startsWith("wayland") && !second->hasFocus()) {
        QEventLoop activation;
        QObject::connect(&app, &QApplication::focusChanged, &activation,
                         [&](QWidget *, QWidget *next) {
            if (next == second)
                activation.quit();
        });
        QTimer::singleShot(5000, &activation, &QEventLoop::quit);
        activation.exec();
        CHECK(second->hasFocus());
    }
    const auto snapshot = [](Editor *pane) { return pane->viewport()->grab().toImage(); };
    const auto originalFirst = snapshot(first);
    CHECK(first->horizontalScrollBar()->maximum() == 0);
    CHECK(second->horizontalScrollBar()->maximum() == 0);
    const auto originalSecond = snapshot(second);
    const auto inserted = QStringLiteral("東京 é");
    press(second, Qt::Key_unknown, {}, inserted);
    CHECK(second->cursor().column == size_t(inserted.size()));
    CHECK(snapshot(first) != originalFirst && snapshot(second) != originalSecond);
    press(second, Qt::Key_Z, primary);
    CHECK(snapshot(first) == originalFirst && snapshot(second) == originalSecond);
    CHECK(window.focusWidget() == second && window.progress().bytes == size_t(bytes.size()));
    CHECK(first->cursor().row == 0 && first->cursor().column == 0);
    CHECK(second->cursor().row == 2 && second->cursor().column == 0);
    press(second, Qt::Key_Home, primary);
    press(second, Qt::Key_G, control);
    auto *jump = window.findChild<QLineEdit *>("query");
    CHECK(jump && jump->isVisible());
    const auto beforeJump = window.progress();
    auto *options = window.findChild<QListWidget *>("options");
    CHECK(options && options->count() == 1);
    jump->insert("150:5");
    CHECK(second->cursor().row == 0 && second->verticalScrollBar()->value() > 0);
    CHECK(first->verticalScrollBar()->value() == 0 && window.focusWidget() == jump);
    CHECK(options->currentItem() && options->currentItem()->text().contains("150"));
    QKeyEvent escape(QEvent::KeyPress, Qt::Key_Escape, {});
    QApplication::sendEvent(jump, &escape);
    CHECK(second->verticalScrollBar()->value() == 0 && window.focusWidget() == second);
    CHECK(second->cursor().row == 0 && window.progress().revision == beforeJump.revision);
    press(second, Qt::Key_G, control);
    jump->setText(":150");
    QKeyEvent enter(QEvent::KeyPress, Qt::Key_Return, {});
    QApplication::sendEvent(jump, &enter);
    app.processEvents();
    CHECK(second->cursor().row == 149);
    const int top = second->verticalScrollBar()->value();
    const auto saved = second->scrollPosition();
    CHECK(top > 0 && saved.row <= 149 && saved.row + second->pageSize() > 149);
    const auto caret = second->inputMethodQuery(Qt::ImCursorRectangle).toRect();
    CHECK(qAbs(caret.top() - second->viewport()->height() / 2) <= 2);
    press(second, Qt::Key_Right, Qt::ShiftModifier);
    auto *iface = QAccessible::queryAccessibleInterface(second);
    CHECK(iface && iface->textInterface() && iface->textInterface()->selectionCount() == 1);
    const int selected = iface->textInterface()->cursorPosition();
    press(second, Qt::Key_G, control);
    jump->insert("2,4");
    CHECK(second->verticalScrollBar()->value() == 0);
    CHECK(iface->textInterface()->selectionCount() == 1 && iface->textInterface()->cursorPosition() == selected);
    QApplication::sendEvent(jump, &escape);
    CHECK(second->verticalScrollBar()->value() == top);
    CHECK(iface->textInterface()->selectionCount() == 1 && iface->textInterface()->cursorPosition() == selected);
    press(second, Qt::Key_G, control);
    jump->insert("150:7");
    QApplication::sendEvent(jump, &enter);
    // La columna 7 está entre la e y su acento combinante.
    CHECK(second->cursor().row == 149 && second->cursor().column == 5);
    CHECK(iface->textInterface()->selectionCount() == 0 && second->verticalScrollBar()->value() == top);
    press(second, Qt::Key_1, primary);
    press(first, Qt::Key_Home, primary);
    press(first, Qt::Key_Z, {}, "z");
    CHECK(window.progress().bytes == size_t(bytes.size() + 1));
    CHECK(second->cursor().row == 149 && second->verticalScrollBar()->value() == top);
    press(first, Qt::Key_2, primary);
    press(second, Qt::Key_Z, primary);
    CHECK(window.progress().bytes == size_t(bytes.size()));
    press(second, Qt::Key_1, primary);
    press(first, Qt::Key_Home, primary);
    press(first, Qt::Key_Y, {}, "y");
    CHECK(closeGroup(window, first, second) == 0);
    const auto cursor = second->cursor();
    press(second, Qt::Key_Backslash, primary);
    CHECK(window.groupCount() == 2);
    CHECK(closeGroup(window, window.editorAt(1), second) == 0);
    CHECK(second->cursor().row == cursor.row && second->cursor().column == cursor.column);
    press(second, Qt::Key_S, primary);
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "y" + bytes);
    file.close();

    press(second, Qt::Key_Home, primary);
    press(second, Qt::Key_Right, Qt::ShiftModifier);
    press(second, Qt::Key_unknown, {}, QStringLiteral("👩🏽‍💻"));
    CHECK(second->cursor().column == size_t(QStringLiteral("👩🏽‍💻").size()));
    press(second, Qt::Key_Backspace);
    CHECK(second->cursor().column == 0 && window.progress().bytes == size_t(bytes.size()));
    bool asked = false;
    QTimer::singleShot(0, &window, [&asked] {
        if (auto *confirm = qobject_cast<QMessageBox *>(QApplication::activeModalWidget())) {
            asked = true;
            confirm->reject();
        }
    });
    CHECK(!window.close() && asked && window.isVisible());
    press(second, Qt::Key_Z, primary);
    press(second, Qt::Key_Z, primary);
    CHECK(window.close());
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "y" + bytes);
    file.close();

    // El atajo cierra toda la ventana. Cancelar conserva los cambios y ambas vistas.
    Window closing;
    CHECK(closing.openFile(file.fileName()));
    closing.show();
    app.processEvents();
    press(closing.editorAt(0), Qt::Key_Backslash, primary);
    CHECK(closing.groupCount() == 2);
    auto *right = closing.editorAt(1);
    press(right, Qt::Key_Z, {}, "z");
    const auto closeWindow = primary | Qt::ShiftModifier;
    QTimer::singleShot(0, &closing, [] {
        if (auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget()))
            box->reject();
    });
    press(right, Qt::Key_W, closeWindow);
    CHECK(closing.isVisible() && closing.groupCount() == 2);
    CHECK(closing.progress().bytes == size_t(bytes.size() + 2));
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "y" + bytes);
    file.close();
    QTimer::singleShot(0, &closing, [] {
        if (auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget()))
            box->button(QMessageBox::Save)->click();
    });
    press(right, Qt::Key_W, closeWindow);
    CHECK(!closing.isVisible());
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "zy" + bytes);
    file.close();

    // Salir protege el documento igual que el cierre de la ventana.
    Window quitting;
    CHECK(quitting.openFile(file.fileName()));
    quitting.show();
    app.processEvents();
    auto *view = quitting.editorAt(0);
    press(view, Qt::Key_K, primary);
    press(view, Qt::Key_Q, primary);
    CHECK(quitting.isVisible());
    press(view, Qt::Key_Q, {}, "q");
    CHECK(quitting.progress().bytes == size_t(bytes.size() + 3));
    bool prompted = false;
    const auto cancelQuit = [&prompted] {
        if (auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget())) {
            prompted = true;
            box->reject();
        }
    };
    QTimer::singleShot(0, &quitting, cancelQuit);
    press(view, Qt::Key_Q, primary);
#ifdef Q_OS_WIN
    CHECK(!prompted && quitting.isVisible());
#else
    CHECK(prompted && quitting.isVisible());
#endif
    auto *menuBar = quitting.findChild<QMenuBar *>();
    CHECK(menuBar);
    QAction *quit = nullptr;
    for (auto *action : menuBar->findChildren<QAction *>()) {
        if (action->menuRole() == QAction::QuitRole) {
            CHECK(!quit);
            quit = action;
        }
    }
    CHECK(quit);
    prompted = false;
    QTimer::singleShot(0, &quitting, cancelQuit);
    quit->trigger();
    CHECK(prompted && quitting.isVisible() && quitting.editorAt(0) == view);
    CHECK(quitting.progress().bytes == size_t(bytes.size() + 3));
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "zy" + bytes);
    file.close();
    press(view, Qt::Key_Z, primary);
#ifdef Q_OS_WIN
    quitting.command("workbench.action.quit");
#else
    press(view, Qt::Key_Q, primary);
#endif
    CHECK(!quitting.isVisible());

    // Dos ventanas independientes. Un guardado obsoleto conserva ambas versiones.
    Window writer, stale;
    CHECK(writer.openFile(file.fileName()) && stale.openFile(file.fileName()));
    writer.show();
    stale.show();
    app.processEvents();
    auto *pending = stale.editorAt(0);
    press(pending, Qt::Key_B, {}, "b");
    press(writer.editorAt(0), Qt::Key_A, {}, "a");
    press(writer.editorAt(0), Qt::Key_S, primary);
    CHECK(writer.close());
    press(pending, Qt::Key_S, primary);
    CHECK(stale.statusBar()->currentMessage().contains("Guardar como"));
    QTimer::singleShot(0, &stale, [] {
        if (auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget()))
            box->button(QMessageBox::Save)->click();
    });
    CHECK(!stale.close() && stale.isVisible());
    CHECK(stale.statusBar()->currentMessage().contains("Guardar como"));
    CHECK(stale.progress().bytes == size_t(bytes.size() + 3) && pending->cursor().column == 1);
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "azy" + bytes);
    file.close();
    press(pending, Qt::Key_Z, primary);
    CHECK(stale.close());

    // No esperar a que el índice haya terminado para editar un archivo grande.
    const auto large = bytes.repeated(800);
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(large) == large.size());
    file.close();
    Window other;
    CHECK(other.openFile(file.fileName()));
    other.show();
    auto *active = other.editorAt(0);
    press(active, Qt::Key_X, {}, "x");
    CHECK(other.progress().indexed < other.progress().bytes);
    press(active, Qt::Key_S, primary);
    // Una confirmación aplazada se cancela con Escape. La siguiente sí se aplica.
    auto *pendingLine = other.findChild<QLineEdit *>("query");
    press(active, Qt::Key_G, control);
    CHECK(pendingLine && pendingLine->isVisible());
    pendingLine->insert("-1");
    QApplication::sendEvent(pendingLine, &enter);
    CHECK(pendingLine->isVisible() && other.progress().indexed < other.progress().bytes);
    QApplication::sendEvent(pendingLine, &escape);
    CHECK(active->cursor().row == 0 && !pendingLine->isVisible());
    press(active, Qt::Key_G, control);
    pendingLine->insert("-2,3");
    QApplication::sendEvent(pendingLine, &enter);
    QEventLoop indexing;
    QTimer poll;
    QObject::connect(&poll, &QTimer::timeout, &indexing, [&] {
        if (!pendingLine->isVisible())
            indexing.quit();
    });
    poll.start(20);
    QTimer::singleShot(10000, &indexing, &QEventLoop::quit);
    if (pendingLine->isVisible())
        indexing.exec();
    poll.stop();
    CHECK(!pendingLine->isVisible() && active->cursor().row == 159999 && active->cursor().column == 2);
    press(active, Qt::Key_W, closeWindow);
    CHECK(!other.isVisible());
    CHECK(file.open(QIODevice::ReadOnly));
    CHECK(file.readAll() == "x" + large);
    file.close();

    // Se puede saltar al final y restaurar una columna aún sin componer.
    const auto wide = QStringLiteral("abc café é 東京 🌍 ").repeated(620);
    CHECK(file.open(QIODevice::WriteOnly));
    CHECK(file.write(wide.toUtf8()) == wide.toUtf8().size());
    file.close();
    Window wideWindow;
    CHECK(wideWindow.openFile(file.fileName()));
    wideWindow.show();
    app.processEvents();
    auto *wideEditor = wideWindow.editorAt(0);
    press(wideEditor, Qt::Key_End);
    CHECK(wideEditor->cursor().column == size_t(wide.size()));
    const int offset = wideEditor->horizontalScrollBar()->value() / 2;
    CHECK(offset > wide.size());
    auto *wideBar = wideEditor->horizontalScrollBar();
    // Inspeccionar el rango antes de que el temporizador mida más segmentos.
    const int fullWidth = wideBar->maximum();
    CHECK(scrollTrack(wideBar) == 0);
    CHECK(wideEditor->cursor().column == size_t(wide.size()));
    press(wideEditor, Qt::Key_Home);
    QKeyEvent insertAtStart(QEvent::KeyPress, Qt::Key_X, {}, "x");
    QApplication::sendEvent(wideEditor, &insertAtStart);
    const int editedWidth = wideBar->maximum();
    CHECK(editedWidth > fullWidth);
    press(wideEditor, Qt::Key_End);
    CHECK(wideBar->maximum() == editedWidth);
    press(wideEditor, Qt::Key_Home);
    press(wideEditor, Qt::Key_Z, primary);
    CHECK(wideBar->maximum() == fullWidth && wideEditor->cursor().column == 0);
    press(wideEditor, Qt::Key_End);
    // La recomposición parcial debe conservar la columna visible al escribir.
    wideEditor->restoreScroll({0, 0});
    CHECK(wideWindow.selectAt(wideEditor->token(), {0, size_t(wide.size() / 2)}, false));
    press(wideEditor, Qt::Key_Right);
    const auto left = wideBar->value();
    CHECK(left > 0);
    press(wideEditor, Qt::Key_X, {}, "x");
    CHECK(wideBar->value() == left);
    press(wideEditor, Qt::Key_Z, primary);
    CHECK(wideBar->value() == left);
    // Al acortar el texto, la barra ya no debe permitir recorrer el espacio vacío.
    press(wideEditor, Qt::Key_A, primary);
    CHECK(wideBar->value() > 0);
    press(wideEditor, Qt::Key_X, {}, "x");
    CHECK(wideBar->maximum() == 0 && wideBar->value() == 0);
    press(wideEditor, Qt::Key_Z, primary);
    CHECK(wideBar->maximum() > offset);
    CHECK(wideWindow.close());

    Window restored;
    CHECK(restored.openFile(file.fileName()));
    restored.show();
    app.processEvents();
    auto *newEditor = restored.editorAt(0);
    newEditor->restoreScroll({offset, 0});
    auto *bar = newEditor->horizontalScrollBar();
    CHECK(bar->value() == offset);
    press(newEditor, Qt::Key_G, control);
    auto *wideLine = restored.findChild<QLineEdit *>("query");
    CHECK(wideLine && wideLine->isVisible());
    wideLine->insert("1:2");
    CHECK(bar->value() == 0);
    QApplication::sendEvent(wideLine, &escape);
    CHECK(bar->value() == offset && newEditor->cursor().column == 0);
    // El temporizador continúa hasta que la barra alcanza el ancho final.
    QEventLoop wait;
    QObject::connect(bar, &QScrollBar::rangeChanged, &wait, [&wait, offset](int, int maximum) {
        if (maximum > offset * 3 / 2)
            wait.quit();
    });
    QTimer::singleShot(3000, &wait, &QEventLoop::quit);
    if (bar->maximum() <= offset * 3 / 2)
        wait.exec();
    CHECK(bar->maximum() > offset * 3 / 2 && bar->value() == offset);
    press(newEditor, Qt::Key_Home);
    CHECK(bar->value() == 0);
    CHECK(restored.close());

    // El archivo cambia de tipo entre apertura y guardado. No se debe cerrar.
    const auto conflict = dir.filePath("conflict.txt");
    QFile target(conflict);
    CHECK(target.open(QIODevice::WriteOnly));
    const auto longLine = QByteArray(8192, 'a') + "\r\nabc";
    CHECK(target.write(longLine) == longLine.size());
    target.close();
    Window recovery;
    CHECK(recovery.openFile(conflict));
    recovery.show();
    app.processEvents();
    auto *pane = recovery.editorAt(0);
    press(pane, Qt::Key_End);
    CHECK(pane->cursor().column == 8192 && pane->horizontalScrollBar()->value() > 0);
    press(pane, Qt::Key_Home);
    CHECK(pane->horizontalScrollBar()->value() == 0);
    const QPointF click(0, pane->fontMetrics().height() + 10);
    QMouseEvent mouse(QEvent::MouseButtonPress, click, click, Qt::LeftButton, Qt::LeftButton, {});
    QApplication::sendEvent(pane->viewport(), &mouse);
    CHECK(pane->cursor().row == 1 && pane->cursor().column == 0);
    // Una edición en la segunda fila conserva el alcance de la primera.
    const int reach = pane->horizontalScrollBar()->maximum();
    // El compositor puede activar la ventana entre eventos. Comparar los
    // glifos de la segunda línea fuera del cursor y del borde de foco.
    const auto letters = [pane] {
        const auto height = std::max(19, pane->fontMetrics().height());
        return pane->viewport()->grab(QRect(76, height + 3, 60, height - 4)).toImage();
    };
    const auto original = letters();
    CHECK(!original.isNull());
    press(pane, Qt::Key_X, {}, "x");
    CHECK(reach > 0 && pane->horizontalScrollBar()->maximum() == reach);
    CHECK(letters() != original);
    press(pane, Qt::Key_Z, primary);
    CHECK(letters() == original);
    press(pane, Qt::Key_X, {}, "x");
    CHECK(target.rename(dir.filePath("preserved.txt")));
    CHECK(QDir().mkdir(conflict));
    QTimer::singleShot(0, &recovery, [] {
        if (auto *confirm = qobject_cast<QMessageBox *>(QApplication::activeModalWidget()))
            confirm->button(QMessageBox::Save)->click();
    });
    CHECK(!recovery.close() && recovery.isVisible());
    CHECK(recovery.statusBar()->currentMessage().contains("Error"));
    CHECK(recovery.progress().bytes == size_t(longLine.size() + 1));
    CHECK(pane->cursor().row == 1 && pane->cursor().column == 1);
    press(pane, Qt::Key_Z, primary);
    CHECK(recovery.close());
    CHECK(target.open(QIODevice::ReadOnly));
    CHECK(target.readAll() == longLine);
    return 0;
}
