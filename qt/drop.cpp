#include "window.h"
#include "controls.h"
#include "editor.h"
#include "group.h"
#include "language.h"
#include "picker.h"
#include "shell.h"
#include <QDir>
#include <QDragEnterEvent>
#include <QMimeData>
#include <QStatusBar>
#include <QUrl>
#include <utility>

// Qt negocia la transferencia. Nunca confirmar MoveAction al proceso de origen.
Editor *Window::dropTarget(const QDropEvent &event) const {
    if (!event.possibleActions().testFlag(Qt::CopyAction) || !event.mimeData()
            || !event.mimeData()->hasUrls() || picker->isVisible())
        return nullptr;
    Editor *active = nullptr;
    Editor *target = nullptr;
    for (int i = 0; i < groupCount(); ++i) {
        auto *group = groupAt(i);
        auto *editor = group->editor();
        if (editor->composing())
            return nullptr;
        if (editor->activeView())
            active = editor;
        if (group->rect().contains(group->mapFrom(this, event.position().toPoint())))
            target = editor;
    }
    return target ? target : active;
}

void Window::dragEnterEvent(QDragEnterEvent *event) {
    if (!dropTarget(*event)) {
        event->ignore();
        return;
    }
    event->setDropAction(Qt::CopyAction);
    event->accept();
}

void Window::dropEvent(QDropEvent *event) {
    event->ignore();
    if (!event->mimeData())
        return;
    const auto urls = event->mimeData()->urls();
    auto *target = dropTarget(*event);
    if (!target || urls.isEmpty())
        return;
    try {
        rust::Vec<rust::String> paths;
        for (const auto &url : urls) {
            const auto path = url.toLocalFile();
            if (!url.isValid() || !url.isLocalFile() || !url.authority().isEmpty()
                    || url.hasQuery() || url.hasFragment() || path.contains(QChar::Null)
                    || !QDir::isAbsolutePath(path) || path.startsWith(":/")
                    || QDir::fromNativeSeparators(path).startsWith("//")) {
                statusBar()->showMessage(tr("Solo se pueden soltar rutas locales absolutas"));
                return;
            }
            const auto bytes = path.toUtf8();
            paths.push_back(rust::String(bytes.constData(), size_t(bytes.size())));
        }
        const auto opened = session->drop_paths(target->token(), std::move(paths));
        if (opened.project || opened.files) {
            event->setDropAction(Qt::CopyAction);
            event->accept();
            statusBar()->clearMessage();
            if (opened.project) {
                language->poll();
                shell->project(session->tree());
            }
            refresh(opened.files);
        }
        if (!opened.errors.empty()) {
            QStringList failures;
            for (const auto &error : opened.errors)
                failures.append(labelOf(error));
            statusBar()->showMessage(failures.join(" · "));
        }
    } catch (const std::exception &error) {
        report(error);
    }
}
