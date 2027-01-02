#include "window.h"
#include "status_feedback.h"
#include "editor.h"
#include "tabs.h"
#include "editor_status.h"
#include "shell.h"
#include "picker.h"
#include "search.h"
#include "language.h"
#include "group.h"
#include "controls.h"
#include "reading.h"
#include "retired_groups.h"
#include <QKeyEvent>
#include <QLabel>
#include <QScopeGuard>
#include <QShortcut>
#include <QSplitter>
#include <QStatusBar>
#include <QTimer>
#include <algorithm>

Window::Window(QSettings *preferences)
    : session(vrs::session()), shell(new Shell(*this, *session, preferences)),
      picker(new Picker(*this, *session, *shell)), search(new SearchPanel(*this, *session, shell)),
      retired(new RetiredGroups(this)), timer(new QTimer(this)), status(new EditorStatus(*this)) {
    Editor::installAccessibility();
    Tabs::installAccessibility();
    setAcceptDrops(true);
    statusBar()->addPermanentWidget(status);
    statusBar()->setFixedHeight(32);
    auto *space = new QWidget(this);
    space->setFixedWidth(70);
    statusBar()->addPermanentWidget(space);
    statusBar()->setSizeGripEnabled(false);
    setCentralWidget(shell);
    language = new LanguageTools(*this, *session, *shell);
    resize(1280, 800);
    statusBar()->setStyleSheet("QStatusBar, QStatusBar QWidget {background:#181818; color:#ccc;} QStatusBar::item {border:none;}");
    connect(timer, &QTimer::timeout, this, [this] {
        try {
            refresh(false, true);
        } catch (const std::exception &error) {
            timer->stop();
            report(error);
        }
    });
#ifdef Q_OS_MACOS
    // Entregar el atajo como tecla para conservar un solo resolvedor.
    // Qt también busca Tab con Mayús cuando recibe Backtab.
    for (const auto mods : {Qt::KeyboardModifiers(Qt::MetaModifier), Qt::MetaModifier | Qt::ShiftModifier}) {
        auto *shortcut = new QShortcut(QKeySequence(QKeyCombination(mods, Qt::Key_Tab)), this);
        connect(shortcut, &QShortcut::activated, this, [this, shortcut, mods] {
            // Qt vuelve a ofrecer como atajo una tecla enviada por el programa.
            shortcut->setEnabled(false);
            const auto restore = qScopeGuard([shortcut] { shortcut->setEnabled(true); });
            QKeyEvent press(QEvent::KeyPress, Qt::Key_Tab, mods);
            QCoreApplication::sendEvent(focusWidget() ? focusWidget() : this, &press);
        });
    }
#endif
}

Window::~Window() {
    timer->stop();
    // Las vistas toman prestada la sesión. Liberarlas antes que el Box.
    delete picker;
    delete language;
    delete retired;
    delete takeCentralWidget();
}

vrs::Progress Window::progress() const {
    return session->progress(false);
}

void Window::beginComposition() {
    session->cancel_input();
    statusBar()->clearMessage();
}

void Window::report(const std::exception &error) {
    showOutcome(statusBar(), QString::fromUtf8(error.what()));
}

bool Window::openFile(const QString &path) {
    const auto bytes = path.toUtf8();
    try {
        session->open_file(rust::Str(bytes.constData(), size_t(bytes.size())));
        statusBar()->clearMessage();
        refresh(true);
        return true;
    } catch (const std::exception &error) {
        report(error);
        return false;
    }
}

void Window::refresh(bool reveal, bool tick, std::optional<size_t> splitFrom) {
    std::optional<EditorScroll> inherited;
    if (splitFrom) {
        // Capturar antes de redistribuir los grupos. El botón también puede
        // dividir una vista que no tenía el foco de teclado.
        for (int i = 0; i < groupCount(); ++i) {
            auto *source = editorAt(i);
            if (source && source->token() == *splitFrom) {
                inherited = source->scrollPosition();
                break;
            }
        }
    }
    if (reveal || splitFrom)
        shell->restorePanel();
    // El temporizador avanza el índice. Una tecla solo necesita las filas
    // iniciales de un documento nuevo y las posiciones que haya solicitado.
    auto panes = session->panes(tick);
    if (session->finish_location()) {
        panes = session->panes(false);
        reveal = true;
    }
    bool pending = false;
    auto *groups = shell->groups();
    // Transferir el foco antes de ocultar la vista evita un segundo
    // aviso de foco para el editor que se está cerrando. Si la nueva vista
    // aún no existe, se enfocará al sincronizar el grupo.
    const auto transferFocus = [&] {
        const auto active = std::find_if(panes.begin(), panes.end(),
                                         [](const auto &pane) { return pane.active; });
        if (active == panes.end())
            return;
        for (int j = 0; j < groups->count(); ++j) {
            auto *editor = editorAt(j);
            if (editor->token() == active->token) {
                editor->setFocus();
                return;
            }
        }
    };
    for (int i = groups->count() - 1; i >= 0; --i) {
        auto *group = groupAt(i);
        if (std::none_of(panes.begin(), panes.end(),
                         [group](const auto &pane) { return pane.group == group->id(); })) {
            if (group->editor()->hasFocus())
                transferFocus();
            retired->retire(group);
        }
    }
    int index = 0;
    for (const auto &pane : panes) {
        auto *group = groupAt(index);
        const bool added = !group || group->id() != pane.group;
        if (added) {
            group = new Group(*this, *session, pane.group);
            groups->insertWidget(index, group);
            readInOrder(groups);
            group->show();
            groups->setSizes(QList<int>(groups->count(), width()));
        }
        ++index;
        group->sync(pane, reveal, tick);
        if (added && pane.active && inherited)
            group->editor()->restoreScroll(*inherited);
        const auto &state = pane.state;
        pending |= state.indexed < state.bytes;
        if (!pane.active)
            continue;
        if (!tick) {
            shell->focusActive(*group->editor());
            search->sync(group->editor(), pane.state.revision);
            shell->syncExtensions(labelOf(pane.language), session->colors().version);
            try {
                shell->showCurrent(*session, group->path());
            } catch (const std::exception &error) {
                // El documento sigue abierto aunque no se pueda leer un directorio.
                report(error);
            }
            shell->cycle(session->recent());
            const auto currentTitle = pane.blank ? shell->root() : labelOf(pane.title);
            setWindowTitle(currentTitle.isEmpty() ? QStringLiteral("VRS") : (pane.dirty ? QStringLiteral("● ") : QString()) + currentTitle + " — VRS");
        }
        status->sync(pane);
    }
    if (!pending)
        timer->stop();
    else if (!timer->isActive())
        timer->start(5);
}

Group *Window::groupAt(int index) const {
    return static_cast<Group *>(shell->groups()->widget(index));
}

int Window::groupCount() const { return shell->groups()->count(); }

Editor *Window::editorAt(int index) const {
    auto *group = groupAt(index);
    return group ? group->editor() : nullptr;
}

bool Window::openProject(const QString &path) {
    const auto bytes = path.toUtf8();
    try {
        session->open_project(rust::Str(bytes.constData(), size_t(bytes.size())));
        language->poll();
        shell->project(session->tree());
        statusBar()->clearMessage();
        refresh(false);
        return true;
    } catch (const std::exception &error) {
        report(error);
        return false;
    }
}

void Window::reload() {
    try {
        session->reload();
        shell->project(session->tree());
        statusBar()->clearMessage();
        refresh(false);
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::explore(uint64_t generation, size_t row, bool permanent) {
    try {
        perform(session->explore(generation, row, permanent));
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::tab(size_t token, vrs::TabAction action) {
    try {
        perform(session->tab(token, action));
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::chooseIndentation(size_t token) {
    try {
        perform(session->indentation_picker(token));
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::setIndentation(size_t token, bool spaces, size_t width) {
    try {
        session->set_indentation(token, spaces, width);
        refresh(true);
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::command(const char *id) {
    try {
        perform(session->command(id));
    } catch (const std::exception &error) {
        report(error);
    }
}

bool Window::event(QEvent *event) {
    // Las rutas de arranque pueden haber creado ya la primera vista.
    // Preparar la vista vacía solo si no se abrió nada antes de mostrar.
    if (event->type() == QEvent::Show && groupCount() == 0) {
        try {
            refresh(false);
        } catch (const std::exception &error) {
            report(error);
        }
    }
#ifdef Q_OS_MACOS
    constexpr auto ctrl = Qt::Key_Meta;
#else
    constexpr auto ctrl = Qt::Key_Control;
#endif
    const bool release = event->type() == QEvent::KeyRelease
        && static_cast<QKeyEvent *>(event)->key() == ctrl
        && !static_cast<QKeyEvent *>(event)->isAutoRepeat();
    if (release || event->type() == QEvent::WindowDeactivate) {
        try {
            if (!release) {
                if (picker->isVisible())
                    picker->dismiss();
                session->cancel_input();
            }
            if (session->finish_cycle(release))
                refresh(false);
        } catch (const std::exception &error) {
            report(error);
        }
    }
    return QMainWindow::event(event);
}
