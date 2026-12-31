#include "window.h"
#include "status_feedback.h"
#include "controls.h"
#include "shell.h"
#include <QAction>
#include <QClipboard>
#include <QCloseEvent>
#include <QGuiApplication>
#include <QFileDialog>
#include "picker.h"
#include "search.h"
#include "language.h"
#include <QMessageBox>
#include <QPushButton>
#include <QStatusBar>


bool Window::importExtension(const QString &path) {
    const auto bytes = path.toUtf8();
    try {
        const auto question = session->command("vrs.importExtension");
        const auto reply = session->answer(question.question, vrs::Choice::Path,
                                           rust::Str(bytes.constData(), size_t(bytes.size())));
        refresh(false);
        return reply.task == vrs::Task::Imported;
    } catch (const std::exception &error) {
        report(error);
        return false;
    }
}

void Window::closeEvent(QCloseEvent *event) {
    event->ignore();
    try {
        if (resolveDialogs(session->close_window()))
            event->accept();
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::perform(vrs::Directive directive) {
    if (resolveDialogs(directive))
        close();
}

vrs::Choice Window::confirmSave(const QString &target) {
    auto *dialog = new QMessageBox(QMessageBox::Question, tr("Cambios sin guardar"), {},
                                  QMessageBox::Save | QMessageBox::Discard | QMessageBox::Cancel, this);
    // Orca anuncia el nombre de la alerta antes del botón Guardar.
    dialog->setAccessibleName(tr("Cambios sin guardar · %1").arg(target));
    dialog->setTextFormat(Qt::PlainText);
#ifdef Q_OS_LINUX
    // La etiqueta seleccionable de Qt envía cambios de texto a AT-SPI
    // aunque no expone una interfaz de edición.
    if (QAccessible::isActive()) {
        dialog->setTextInteractionFlags(Qt::NoTextInteraction);
        dialog->setContextMenuPolicy(Qt::ActionsContextMenu);
        dialog->addAction(tr("Copiar ruta"), QKeySequence::Copy, dialog, [dialog, target] {
            if (dialog->isVisible() && dialog->isEnabled())
                QGuiApplication::clipboard()->setText(target);
        });
    }
#endif
    dialog->setText(tr("¿Guardar los cambios de «%1»?").arg(target));
    dialog->setDefaultButton(QMessageBox::Save);
    dialog->setEscapeButton(QMessageBox::Cancel);
    const auto button = dialog->exec();

    // El lector aún consulta los botones después del cierre. Una respuesta
    // tardía nunca debe llegar a la pregunta del documento siguiente.
    dialog->setEnabled(false);
    if (lastPrompt)
        lastPrompt->deleteLater();
    lastPrompt = QAccessible::isActive() ? dialog : nullptr;
    if (!lastPrompt)
        dialog->deleteLater();

    if (button == QMessageBox::Save)
        return vrs::Choice::Save;
    if (button == QMessageBox::Discard)
        return vrs::Choice::Discard;
    return vrs::Choice::Cancel;
}

// El modelo conserva la continuación. Qt solo resuelve la pregunta actual.
bool Window::resolveDialogs(vrs::Directive directive) {
    using vrs::Task;
    using vrs::Choice;
    statusBar()->clearMessage();
    for (;;) {
        if (directive.task == Task::Exit)
            return true;
        if (directive.task == Task::CloseSearch) {
            // El primer Escape puede cancelar la búsqueda sin cerrar el panel.
            // Refrescar los grupos aquí movería el teclado al editor.
            search->escape();
            return false;
        }
        if (directive.task == Task::Project)
            shell->project(session->tree());
        QPointer<QWidget> origin;
        if (directive.task == Task::GoLine && focusWidget() && statusBar()->isAncestorOf(focusWidget()))
            origin = focusWidget();
        if (directive.task == Task::Refresh
            || directive.task == Task::Find || directive.task == Task::FindProject
            || directive.task == Task::GoLine)
            shell->restorePanel();
        if (directive.task == Task::Split)
            refresh(false, false, directive.split_from);
        else
            refresh(directive.task == Task::Reveal);
        if (directive.saved)
            showOutcome(statusBar(), tr("Guardado"), 2500);
        auto choice = Choice::Cancel;
        QString path;
        switch (directive.task) {
        case Task::ConfirmClearHistory: {
            QMessageBox dialog(QMessageBox::Warning, tr("Clear Command History"),
                               tr("Do you want to clear the history of recently used commands?"),
                               QMessageBox::Cancel, this);
            dialog.setInformativeText(tr("This action is irreversible!"));
            auto *clear = dialog.addButton(tr("Clear"), QMessageBox::AcceptRole);
            dialog.setDefaultButton(clear);
            dialog.exec();
            if (dialog.clickedButton() == clear)
                session->clear_command_history();
            return false;
        }
        case Task::Confirm:
            choice = confirmSave(labelOf(session->confirmation_target(directive.question)));
            break;
        case Task::SaveAs:
            path = QFileDialog::getSaveFileName(this, tr("Guardar como"));
            choice = Choice::Path;
            break;
        case Task::Secondary: shell->toggleSecondary(); return false;
        case Task::FocusSide: shell->focusSide(); return false;
        case Task::CloseSide: shell->closeSide(); return false;
        case Task::MoveSide:
            if (!shell->moveSide())
                statusBar()->showMessage(tr("No se pudo guardar la posición de la barra lateral"), 5000);
            return false;
        case Task::Sidebar: shell->toggleSide(); return false;
        case Task::Panel: shell->togglePanel(); return false;
        case Task::MaximizePanel: shell->toggleMaximizedPanel(); return false;
        case Task::Folder:
            path = QFileDialog::getExistingDirectory(this, tr("Abrir carpeta"));
            choice = Choice::Path;
            break;
        case Task::Open:
            path = QFileDialog::getOpenFileName(this, tr("Abrir archivo"));
            choice = Choice::Path;
            break;
        case Task::Indentation:
        case Task::TabWidth:
        case Task::GoLine:
        case Task::Keyboard:
        case Task::Palette:
        case Task::Quick:
            picker->start(directive.task, origin);
            return false;
        case Task::Language:
            language->poll();
            return false;
        case Task::Find:
        case Task::FindProject:
            search->start(directive.task == Task::FindProject);
            return false;
        case Task::Import:
            path = QFileDialog::getExistingDirectory(this, tr("Carpeta que contiene package.json"));
            choice = Choice::Path;
            break;
        case Task::Imported:
            statusBar()->showMessage(tr("Recursos importados. Código de la extensión desactivado."), 4500);
            shell->showExtensions();
            return false;
        case Task::Explorer:
            shell->showExplorer();
            return false;
        case Task::Extensions:
            shell->showExtensions();
            return false;
        case Task::Waiting:
            statusBar()->showMessage(tr("Waiting for second key of chord…"), 4000);
            return false;
        default: return false;
        }
        const auto bytes = path.toUtf8();
        directive = session->answer(directive.question, choice,
                                    rust::Str(bytes.constData(), size_t(bytes.size())));
    }
}
