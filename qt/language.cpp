#include "language.h"
#include "controls.h"
#include "editor.h"
#include "input_focus.h"
#include "shell.h"
#include "window.h"
#include <QKeyEvent>
#include <QLabel>
#include <QListWidget>
#include <QStatusBar>
#include <QTimer>
#include <algorithm>

LanguageTools::LanguageTools(Window &owner, vrs::Session &session, Shell &ui)
    : QObject(&owner), window(owner), model(session), shell(ui), timer(new QTimer(this)),
      indicator(new QLabel(&owner)), issues(new QListWidget(&ui)), menu(new QListWidget(&ui)) {
    indicator->setObjectName("rustStatus");
    indicator->hide();
    window.statusBar()->insertPermanentWidget(0, indicator);
    issues->setObjectName("diagnostics");
    issues->setAccessibleName(tr("Problemas del documento activo"));
    issues->setStyleSheet("QListWidget {border:none;} QListWidget::item {padding:4px;}"
                          "QListWidget::item:selected {background:#04395e;}");
    shell.installProblems(issues);
    menu->setObjectName("suggestions");
    menu->setAccessibleName(tr("Sugerencias de rust-analyzer"));
    menu->setStyleSheet("QListWidget {background:#252526;border:1px solid #454545;}"
                        "QListWidget::item {padding:3px;} QListWidget::item:selected {background:#04395e;}");
    menu->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    menu->hide();
    menu->installEventFilter(this);
    connect(menu, &QListWidget::itemClicked, this, [this] { choose(menu->currentRow()); });
    connect(issues, &QListWidget::itemClicked, this, [this] { problem(issues->currentRow()); });
    issues->installEventFilter(this);
    connect(timer, &QTimer::timeout, this, &LanguageTools::poll);
}

void LanguageTools::clear() {
    timer->stop();
    indicator->hide();
    menu->hide();
    issues->clear();
    shell.problems(false);
}

void LanguageTools::poll() {
    try {
        const auto *editor = dynamic_cast<Editor *>(window.focusWidget());
        auto update = model.language_update(!editor || editor->composing() || !window.isActiveWindow());
        if (!update.running) {
            clear();
            return;
        }
        if (!timer->isActive())
            timer->start(40);
        indicator->setText(update.ready ? "rust-analyzer" : tr("rust-analyzer · iniciando…"));
        indicator->show();
        if (update.changed) {
            generation = update.generation;
            issues->clear();
            for (const auto &row : update.problems) {
                auto *item = new QListWidgetItem(labelOf(row), issues);
                item->setToolTip(item->text().toHtmlEscaped());
            }
            shell.problems(!update.problems.empty());
        }
        if (!update.message.empty())
            window.statusBar()->showMessage(labelOf(update.message), 6000);
        if (update.reveal)
            window.refresh(true);
        suggestions(update);
    } catch (const std::exception &error) {
        window.report(error);
        // La sesión descarta el cliente al perder el transporte. Un fallo de
        // navegación, en cambio, deja activo el servidor para el siguiente lote.
    }
}

void LanguageTools::suggestions(const vrs::LanguageUpdate &update) {
    if (update.menu == 0) {
        menu->hide();
        return;
    }
    if (update.suggestions.empty())
        return;
    auto *editor = dynamic_cast<Editor *>(window.focusWidget());
    if (!editor) {
        model.dismiss_suggestions();
        return;
    }
    serial = update.menu;
    menu->clear();
    for (const auto &label : update.suggestions)
        menu->addItem(labelOf(label));
    menu->setCurrentRow(0);
    const auto box = editor->inputMethodQuery(Qt::ImCursorRectangle).toRect();
    const auto point = editor->mapTo(&shell, box.bottomLeft());
    const int w = std::min(420, shell.width());
    const int h = std::min({240, 4 + menu->count() * 25, shell.height()});
    const int top = point.y() + h > shell.height() ? point.y() - box.height() - h : point.y();
    menu->setGeometry(std::clamp(point.x(), 0, shell.width() - w), std::max(0, top), w, h);
    menu->show();
    menu->raise();
    menu->setFocus();
}

bool LanguageTools::eventFilter(QObject *control, QEvent *event) {
    if ((control == menu || control == issues)
        && discardLateInput(*static_cast<QWidget *>(control), event))
        return true;
    if (control == menu && event->type() == QEvent::FocusOut) {
        model.dismiss_suggestions();
        menu->hide();
    }
    if (event->type() != QEvent::KeyPress)
        return false;
    const auto key = static_cast<QKeyEvent *>(event)->key();
    const bool enter = key == Qt::Key_Return || key == Qt::Key_Enter;
    if (control == issues && enter) {
        problem(issues->currentRow());
        return true;
    }
    if (control != menu)
        return false;
    if (enter || key == Qt::Key_Tab) {
        choose(menu->currentRow());
        return true;
    }
    if (key != Qt::Key_Escape)
        return false;
    model.dismiss_suggestions();
    menu->hide();
    try {
        window.refresh(false);
    } catch (const std::exception &error) {
        window.report(error);
    }
    return true;
}

void LanguageTools::choose(int row) {
    if (row < 0)
        return;
    try {
        const auto directive = model.complete(serial, size_t(row));
        menu->hide();
        window.perform(directive);
    } catch (const std::exception &error) {
        menu->hide();
        window.report(error);
    }
}

void LanguageTools::problem(int row) {
    if (row < 0)
        return;
    try {
        window.perform(model.problem(generation, size_t(row)));
    } catch (const std::exception &error) {
        window.report(error);
    }
}
