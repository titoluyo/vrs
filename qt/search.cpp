#include "search.h"
#include "controls.h"
#include "input_focus.h"
#include "editor.h"
#include "shell.h"
#include "window.h"
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QTimer>
#include <algorithm>

SearchPanel::SearchPanel(Window &window, vrs::Session &session, Shell *parent)
    : QFrame(parent), owner(window), model(session), shell(parent),
      heading(new QLabel(tr("SEARCH"), this)), query(new QLineEdit(this)),
      stop(tool(this, "■", tr("Cancelar búsqueda"))), summary(new QLabel(this)),
      rows(new QListWidget(this)), delay(new QTimer(this)), updates(new QTimer(this)) {
    hide();
    setObjectName("searchPanel");
    setStyleSheet(R"(
        #searchPanel {background:#202020;border:1px solid #393939;border-radius:5px;}
        #searchPanel QLabel {background:transparent;}
        #searchText {background:#313131;border:1px solid #494949;padding:4px;}
        #searchText:focus {border-color:#0078d4;}
        #searchHits {background:#202020;border:none;}
        #searchHits::item {padding:4px;}
        #searchHits::item:selected {background:#04395e;color:white;}
    )");
    auto *layout = arrange<QVBoxLayout>(this, 8);
    layout->setSpacing(5);
    layout->addWidget(heading);
    auto *input = new QHBoxLayout;
    // Conservar espacio para el campo y los cuatro botones en mosaicos estrechos.
    query->setMinimumWidth(24);
    query->setObjectName("searchText");
    query->setPlaceholderText(tr("Search"));
    input->addWidget(query, 1);
    auto *previous = tool(this, "↑", tr("Resultado anterior"));
    auto *next = tool(this, "↓", tr("Resultado siguiente"));
    auto *close = tool(this, "×", tr("Cerrar búsqueda"));
    for (auto *button : {previous, next, stop, close})
        input->addWidget(button);
    layout->addLayout(input);
    summary->setTextFormat(Qt::PlainText);
    summary->setObjectName("searchStatus");
    summary->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
    layout->addWidget(summary);
    rows->setObjectName("searchHits");
    rows->setAccessibleName(tr("Resultados de búsqueda"));
    rows->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    rows->setUniformItemSizes(true);
    layout->addWidget(rows, 1);
    delay->setSingleShot(true);
    delay->setInterval(150);
    updates->setInterval(16);
    setFocusProxy(query);
    query->installEventFilter(&owner);
    rows->installEventFilter(&owner);
    // Qt llama primero al último filtro. Validar el foco antes de resolver atajos.
    rows->installEventFilter(this);
    query->installEventFilter(this);
    connect(query, &QLineEdit::textEdited, this, &SearchPanel::schedule);
    connect(delay, &QTimer::timeout, this, &SearchPanel::submit);
    connect(updates, &QTimer::timeout, this, &SearchPanel::poll);
    connect(previous, &QToolButton::clicked, this, [this] { step(-1); });
    connect(next, &QToolButton::clicked, this, [this] { step(1); });
    connect(stop, &QToolButton::clicked, this, &SearchPanel::escape);
    connect(close, &QToolButton::clicked, this, &SearchPanel::dismiss);
    connect(rows, &QListWidget::itemClicked, this, [this] { choose(rows->currentRow()); });
    connect(rows, &QListWidget::itemActivated, this, [this] { choose(rows->currentRow()); });
}

void SearchPanel::start(bool inProject) {
    hide();
    project = inProject;
    shell->dockSearch(this, project);
    heading->setVisible(project);
    rows->setVisible(project);
    query->setAccessibleName(project ? tr("Buscar en carpeta") : tr("Buscar en archivo"));
    show();
    raise();
    position();
    query->selectAll();
    query->setFocus();
}

void SearchPanel::showEvent(QShowEvent *event) {
    QFrame::showEvent(event);
    schedule();
}

void SearchPanel::hideEvent(QHideEvent *event) {
    delay->stop();
    updates->stop();
    model.stop_search(true);
    QFrame::hideEvent(event);
}

void SearchPanel::position() {
    if (project || !active || !isVisible())
        return;
    const int w = std::clamp(active->width() - 24, 240, 440);
    const auto corner = active->mapTo(shell, QPoint(active->width() - 12, 0));
    setGeometry(std::max(0, corner.x() - w), corner.y(), w, sizeHint().height());
}

void SearchPanel::sync(Editor *editor, uint64_t newRevision) {
    const bool changed = active != editor || revision != newRevision;
    if (active != editor) {
        if (active)
            active->removeEventFilter(this);
        active = editor;
        active->installEventFilter(this);
    }
    revision = newRevision;
    if (!project && isVisible()) {
        position();
        if (changed)
            schedule();
    }
}

bool SearchPanel::eventFilter(QObject *object, QEvent *event) {
    if (object == active && (event->type() == QEvent::Resize || event->type() == QEvent::Move))
        position();
    if (object != query && object != rows)
        return false;
    // Conservar la consulta y sus resultados, pero no un salto solicitado
    // antes de cambiar de foco, incluso si el usuario ya volvió al campo.
    const auto type = event->type();
    if (type == QEvent::FocusOut || type == QEvent::WindowDeactivate)
        waiting = 0;
    if (discardLateInput(*static_cast<QWidget *>(object), event))
        return true;
    if (type != QEvent::KeyPress)
        return false;
    auto *key = static_cast<QKeyEvent *>(event);
    const bool enter = key->key() == Qt::Key_Return || key->key() == Qt::Key_Enter;
    if (object == rows) {
        // En macOS Intro no siempre activa una fila de QListWidget.
        if (!enter || (key->modifiers() & ~Qt::KeypadModifier))
            return false;
        choose(rows->currentRow());
        return true;
    }
    if (enter) {
        step(key->modifiers().testFlag(Qt::ShiftModifier) ? -1 : 1);
        return true;
    }
    if (key->key() == Qt::Key_Down && project && rows->count()) {
        rows->setFocus();
        rows->setCurrentRow(0);
        return true;
    }
    return false;
}

void SearchPanel::schedule() {
    delay->stop();
    updates->stop();
    waiting = 0;
    rows->clear();
    summary->clear();
    stop->hide();
    try {
        generation = model.search("", project);
        if (!query->text().isEmpty())
            delay->start();
    } catch (const std::exception &exception) {
        error(exception);
    }
}

void SearchPanel::submit() {
    delay->stop();
    rows->clear();
    try {
        const auto bytes = query->text().toUtf8();
        generation = model.search(rust::Str(bytes.constData(), size_t(bytes.size())), project);
        updates->start();
        poll();
    } catch (const std::exception &exception) {
        error(exception);
    }
}

void SearchPanel::poll() {
    try {
        auto update = model.search_update(generation, size_t(rows->count()));
        for (const auto &row : update.rows) {
            auto *item = new QListWidgetItem(labelOf(row), rows);
            item->setToolTip(item->text().toHtmlEscaped());
        }
        stop->setVisible(update.pending);
        const auto count = rows->count() == 1 ? tr("1 resultado") : tr("%1 resultados").arg(rows->count());
        summary->setText(count + " · " + labelOf(update.status));
        if (!update.pending)
            updates->stop();
        resolveStep();
    } catch (const std::exception &exception) {
        error(exception);
    }
}

void SearchPanel::step(int delta) {
    waiting = delta;
    waitingFocus = owner.focusWidget();
    if (delay->isActive())
        submit();
    else
        resolveStep();
}

void SearchPanel::resolveStep() {
    if (!waiting)
        return;
    // Una ventana inactiva puede cambiar su foco interno sin emitir FocusOut.
    if (!waitingFocus || owner.focusWidget() != waitingFocus) {
        waiting = 0;
        return;
    }
    const int count = rows->count();
    const int current = rows->currentRow();
    // Solo se puede volver al extremo opuesto cuando se conoce la última fila.
    if (updates->isActive() && (waiting < 0 ? current <= 0 : current + 1 >= count))
        return;
    const int delta = waiting;
    waiting = 0;
    if (!count)
        return;
    if (current < 0)
        choose(delta < 0 ? count - 1 : 0);
    else
        choose((current + count + delta) % count);
}

void SearchPanel::choose(int row) {
    waiting = 0;
    if (row < 0)
        return;
    try {
        owner.perform(model.search_hit(generation, size_t(row)));
        rows->setCurrentRow(row);
        if (!project)
            query->setFocus();
    } catch (const std::exception &exception) {
        // Una ruta puede haberse abierto antes de detectar que cambió el texto.
        try {
            owner.refresh(false);
        } catch (const std::exception &refreshError) {
            error(refreshError);
            return;
        }
        error(exception);
    }
}

void SearchPanel::error(const std::exception &exception) {
    updates->stop();
    stop->hide();
    model.stop_search(false);
    summary->setText(QString::fromUtf8(exception.what()));
    owner.report(exception);
}

void SearchPanel::escape() {
    if (!updates->isActive()) {
        dismiss();
        return;
    }
    waiting = 0;
    model.stop_search(false);
    poll();
}

void SearchPanel::dismiss() {
    hide();
    if (project)
        shell->dockSearch(this, false);
    if (active)
        active->setFocus();
}
