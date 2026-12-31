#include "picker.h"
#include "file_rows.h"
#include "controls.h"
#include "input_focus.h"
#include "window.h"
#include "shell.h"
#include "title_bar.h"
#include "editor.h"
#include "keybindings.h"
#include "keybinding_tools.h"
#include <QKeyEvent>
#include <QApplication>
#include <QLineEdit>
#include <QListWidget>
#include <QTimer>
#include <QStyle>
#include <QLabel>
#include <QStatusBar>
#include <QPainter>
#include <algorithm>

using vrs::Task;

static bool indentationPicker(Task task) {
    return task == Task::Indentation || task == Task::TabWidth;
}

Picker::Picker(Window &window, vrs::Session &session, const Shell &theme)
    : QFrame(&window), owner(window), shell(theme), model(session), query(new QLineEdit(this)), feedback(query),
      list(new QListWidget(this)),
      files(new FileRows(list, [this] { accept(true); }, [this](int row) { forgetRecent(row); })),
      commands(commandRenderer(list, [this] { inspectShortcut(); })), poll(new QTimer(this)),
      shade(new QFrame(&window)), field(new QHBoxLayout), table(new QWidget(this)),
      bindings(new Keybindings(table)) {
    setFont(theme.font());
    shade->hide();
    shade->setStyleSheet("background:rgba(0,0,0,128);");
    shade->installEventFilter(this);
    QPixmap keyboard(28, 20);
    keyboard.setDevicePixelRatio(2);
    keyboard.fill(Qt::transparent);
    QPainter painter(&keyboard);
    painter.setPen(QColor("#ccc"));
    painter.drawRect(1, 1, 11, 7);
    for (int x = 3; x <= 11; x += 2)
        painter.drawPoint(x, 3);
    painter.drawLine(4, 6, 9, 6);
    painter.end();
    header = new KeybindingHeader(this, keyboard, [this] { place(); }, [this] { cancel(); });
    tools = new KeybindingTools(query, keyboard, [this] { updateResults(true); }, [this](bool priority) {
        model.set_keybinding_precedence(priority);
        updateResults(true);
    });
    hide();
    setObjectName("picker");
    query->setObjectName("query");
    list->setObjectName("options");
    list->setAccessibleName(tr("Resultados"));
    list->setFocusPolicy(Qt::NoFocus);
    list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    setStyleSheet(theme.styleSheet() +
#ifdef Q_OS_LINUX
        "#keyboard #query {font-family:'Noto Sans';}"
#endif
        R"(
        #picker {background:#222; border:1px solid #393939; border-radius:8px;}
        #query {background:#313131; border:1px solid #0078d4; border-radius:4px; padding:4px;}
        #keyboard {background:#1f1f1f; border:1px solid #2b2b2b; border-radius:7px;}
        #keyboard #query {font-size:14px; padding:4px 8px;}
        #keyboard #query:!focus {border-color:#3c3c3c;}
        #options {background:#222; border:none;outline:0;}
        #options::item {padding-left:10px;height:23px;}
        #options::item:hover:!selected {background:#2a2d2e;border-radius:4px;}
        #options::item:selected {color:white;background:#04395e;border-radius:4px;}
    )");
    query->setFixedHeight(27);
    auto *layout = arrange<QVBoxLayout>(this, 7);
    layout->setSpacing(5);
    layout->addWidget(header);
    field->addWidget(query);
    layout->addLayout(field);
    table->setStyleSheet("background:#1f1f1f;");
    auto *rows = arrange<QHBoxLayout>(table);
    rows->setContentsMargins(27, 0, 0, 0);
    rows->addWidget(bindings);
    layout->addWidget(table, 1);
    layout->addWidget(list, 1);
    poll->setInterval(40);
    query->installEventFilter(this);
    bindings->installEventFilter(this);
    connect(qApp, &QApplication::focusChanged, this, [this](QWidget *old, QWidget *now) {
        if (isVisible() && mode == Task::Keyboard && (old == query || old == bindings)
            && now != query && now != bindings)
            dismiss();
    });
    window.installEventFilter(this);
    connect(poll, &QTimer::timeout, this, [this] { updateResults(false); });
    connect(query, &QLineEdit::textEdited, this, [this] { updateResults(true); });
    connect(query, &QLineEdit::returnPressed, this, [this] { accept(); });
    connect(list, &QListWidget::itemClicked, this, [this] { accept(); });
}

void Picker::start(Task task, QWidget *origin, const QString &preset) {
    returnFocus = origin;
    restorePreview();
    mode = Task::Ignored;
    shade->hide();
    const bool keyboard = task == Task::Keyboard;
    setObjectName(keyboard ? "keyboard" : "picker");
    style()->unpolish(this);
    style()->polish(this);
    style()->unpolish(query);
    style()->polish(query);
    query->setFixedHeight(keyboard ? 30 : 27);
    tools->enableForTable(keyboard);
    const int margin = keyboard ? 0 : 7;
    layout()->setContentsMargins(margin, margin, margin, margin);
    field->setContentsMargins(keyboard ? 27 : 0, 0, keyboard ? 10 : 0, 0);
    layout()->setSpacing(keyboard ? 11 : 5);
    header->setVisible(keyboard);
    table->setVisible(keyboard);
    list->setVisible(!keyboard);
    if (keyboard) {
        shade->show();
        shade->raise();
    }
    // Al recibir el foco el lector consulta el nombre y el texto de ayuda.
    // El campo se reutiliza también al pasar de una lista a otra.
    switchMode(task);
    query->setText(task == Task::Palette ? ">" : task == Task::GoLine ? ":" : preset);
    show();
    raise();
    query->setFocus();
    updateResults(true);
}

void Picker::switchMode(Task task) {
    if (task == mode)
        return;
    restorePreview();
    if (task == Task::GoLine) {
        for (int i = 0; i < owner.groupCount(); ++i) {
            auto *editor = owner.editorAt(i);
            if (editor && editor->activeView()) {
                source = editor;
                originalScroll = editor->scrollPosition();
                break;
            }
        }
    }
    mode = task;
    list->setItemDelegate(task == Task::Quick ? files : commands);
    if (task != Task::Keyboard) {
        const bool compact = task == Task::Quick || task == Task::Palette || indentationPicker(task);
        list->setVerticalScrollMode(task == Task::Palette ? QAbstractItemView::ScrollPerPixel
                                                        : QAbstractItemView::ScrollPerItem);
        // La altura mínima implícita de QListWidget comprimía el espacio
        // sobre la primera fila al filtrar hasta un único resultado.
        list->setSizePolicy(QSizePolicy::Expanding, compact ? QSizePolicy::Ignored : QSizePolicy::Expanding);
        const int inset = compact ? 6 : 7;
        layout()->setContentsMargins(inset, inset, inset, 7);
        layout()->setSpacing(compact ? 6 : 5);
        query->setFixedHeight(compact ? 28 : 27);
    }
    const auto label = task == Task::Quick ? tr("Search files by name") :
        task == Task::Indentation ? tr("Select Action") :
        task == Task::TabWidth ? tr("Select Tab Size for Current File") :
        task == Task::Keyboard ? tr("Keyboard Shortcuts") :
        task == Task::GoLine ? tr("Go to Line") : tr("Command Palette");
    query->setAccessibleName(label);
    query->setPlaceholderText(task == Task::Keyboard ? tr("Type to search in keybindings") : label);
}

void Picker::restorePreview() {
    feedback.clear();
    poll->stop();
    confirmPending = false;
    cyclingFiles = false;
    if (source) {
        source->clearLinePreview();
        source->restoreScroll(originalScroll);
        source.clear();
    }
}

void Picker::dismiss() {
    returnFocus.clear();
    restorePreview();
    shade->hide();
    hideResults();
    model.cancel_input();
}

void Picker::hideResults() {
    // Una fila actual sigue exponiendo FOCUSED en AT-SPI aunque la lista
    // ya se encuentre oculta. No conservarla al aceptar o cancelar.
    list->setCurrentRow(-1);
    // Al ocultar un campo con foco, Qt elegiría el siguiente control del
    // orden de tabulación (la posición del cursor en la barra de estado).
    // El comando o la cancelación ya decide adónde devolver el teclado.
    mode = Task::Ignored;
    if (query->hasFocus())
        query->clearFocus();
    hide();
}

void Picker::updateResults(bool changed, const QString &removed) {
    if (mode == Task::Ignored)
        return;
    const auto text = query->text().toUtf8();
    // Si aún no se navegó con las flechas, seguir al mejor resultado de cada lote.
    if (changed) {
        navigated = false;
        cyclingFiles = false;
    }
    try {
        auto matches = model.filter_visible(rust::Str(text.constData(), size_t(text.size())), shell.primaryVisible());
        generation = matches.generation;
        if (list->itemDelegate() != files)
            list->clear();
        else if (matches.task != Task::Quick)
            files->clear();
        switchMode(matches.task);
        if (mode == Task::GoLine) {
            updateLine(!changed && confirmPending);
            if (isHidden())
                return;
        } else {
            if (mode == Task::Keyboard) {
                bindings->replace(matches.bindings, query->text().trimmed());
            } else if (indentationPicker(mode)) {
                for (const auto &entry : matches.indentation)
                    addIndentOption(list, entry);
            } else if (mode == Task::Palette) {
                for (const auto &entry : matches.bindings)
                    addCommand(list, entry);
            }
            if (mode == Task::Quick)
                files->replace(matches, navigated, text.isEmpty());
            if (matches.pending)
                poll->start();
            else
                poll->stop();
        }
    } catch (const std::exception &error) {
        dismiss();
        owner.report(error);
        return;
    }
    if (mode != Task::Quick && list->currentRow() < 0 && list->count())
        list->setCurrentRow(0);
    if (mode == Task::Quick)
        feedback.files(*list, poll->isActive(), removed);
    else if (mode == Task::Palette || indentationPicker(mode))
        feedback.commands(*list);
    place();
}

void Picker::updateLine(bool confirm) {
    if (!source || !source->activeView()) {
        dismiss();
        return;
    }
    const auto text = query->text().toUtf8();
    const auto target = model.line_target(source->token(), rust::Str(text.constData(), size_t(text.size())));
    confirmPending = confirm && target.pending;
    poll->stop();
    if (!target.valid) {
        source->clearLinePreview();
        source->restoreScroll(originalScroll);
        const auto state = model.progress(false);
        if (state.indexed < state.bytes)
            poll->start();
        if (target.pending)
            list->addItem(tr("Indexing lines…"));
        else if (state.indexed < state.bytes)
            list->addItem(tr("Type a line number to go to."));
        else
            list->addItem(tr("Type a line number to go to (from 1 to %1).").arg(qulonglong(state.lines)));
        return;
    }
    const auto at = target.position;
    source->previewLine(at);
    if (confirm) {
        model.point(source->token(), at, false);
        source->clearLinePreview();
        source.clear();
        dismiss();
        owner.refresh(true);
        return;
    }
    const auto line = qulonglong(at.row + 1);
    if (target.explicit_column)
        list->addItem(tr("Press 'Enter' to go to line %1 at column %2.").arg(line).arg(qulonglong(at.column + 1)));
    else
        list->addItem(tr("Press 'Enter' to go to line %1 or enter colon : to add a column number.").arg(line));
}

void Picker::place() {
    if (mode == Task::Keyboard) {
        shade->setGeometry(parentWidget()->rect());
        if (header->expanded()) {
            setGeometry(parentWidget()->rect().adjusted(8, TitleBar::Height, -8, -TitleBar::Height));
            return;
        }
        const auto bounds = parentWidget()->size();
        const int available = bounds.height() - owner.statusBar()->height();
        const QSize size(bounds.width() * 4 / 5, std::max(1, available * 4 / 5 - 2));
        setGeometry((bounds.width() - size.width()) / 2, (bounds.height() - size.height()) / 2,
                    size.width(), size.height());
        return;
    }
    const int width = std::min(602, parentWidget()->width() - 16);
    const bool history = mode == Task::Quick && query->text().isEmpty();
    const int rows = std::clamp(list->count(), history ? 0 : 1, 14);
    const bool compact = mode == Task::Quick || mode == Task::Palette || indentationPicker(mode);
    const int partial = mode == Task::Palette && list->count() > rows ? 6 : 0;
    const int height = std::min(parentWidget()->height() - 18, compact ? 49 + 22 * rows + partial : 48 + 23 * rows);
    const int frame = compact ? frameWidth() : 0;
    setGeometry((parentWidget()->width() - width) / 2 + frame, 6, width, height);
}

void Picker::accept(bool beside) {
    if (mode == Task::Keyboard || list->currentRow() < 0 || (mode == Task::Quick && files->waiting()))
        return;
    try {
        if (mode == Task::GoLine) {
            list->clear();
            updateLine(true);
            if (isVisible() && list->count())
                list->setCurrentRow(0);
            return;
        }
        poll->stop();
        feedback.clear();
        const auto row = size_t(list->currentRow());
        hideResults();
        owner.perform(beside ? model.choose_beside(generation, row) : model.choose(generation, row));
    } catch (const std::exception &error) {
        dismiss();
        owner.report(error);
    }
}

void Picker::forgetRecent(int row) {
    const auto *item = list->item(row);
    if (!item || mode != Task::Quick || !query->text().isEmpty())
        return;
    // La actualización reutiliza la fila para otra ruta o la destruye.
    const auto removed = item->text();
    try {
        model.forget_recent(generation, size_t(row));
        // Mantener la selección por identidad. Si se quitó, no abrir otra al soltar Ctrl.
        cyclingFiles = false;
        navigated = true;
        updateResults(false, removed);
    } catch (const std::exception &error) {
        dismiss();
        owner.report(error);
    }
}

void Picker::inspectShortcut() {
    const auto id = commandId(list);
    if (mode != Task::Palette || id.isEmpty())
        return;
    try {
        // Consultar la asignación no ejecuta la fila ni altera el historial.
        const auto result = model.command("workbench.action.openGlobalKeybindings");
        start(result.task, returnFocus.data(), "@command:" + id);
        if (bindings->topLevelItemCount()) {
            bindings->setCurrentItem(bindings->topLevelItem(0));
            bindings->setFocus();
        }
    } catch (const std::exception &error) {
        dismiss();
        owner.report(error);
    }
}

void Picker::cancel() {
    const auto origin = returnFocus;
    // En Atajos, refresh devuelve el foco y focusChanged cierra la tabla.
    // Ocultarla primero haría que Qt enfocara la barra de estado al pasar.
    if (mode != Task::Keyboard)
        dismiss();
    try {
        owner.refresh(false);
        if (origin && origin->isVisible())
            origin->setFocus();
    } catch (const std::exception &error) {
        owner.report(error);
    }
    if (isVisible())
        dismiss();
}

bool Picker::eventFilter(QObject *object, QEvent *event) {
    // El campo se reutiliza. Una edición tardía con el selector cerrado
    // volvería a filtrar sobre una sesión cancelada y anularía el próximo atajo.
    if ((object == query || object == bindings)
        && discardLateInput(*static_cast<QWidget *>(object), event))
        return true;
    if (isHidden())
        return false;
    if (object == parentWidget() && event->type() == QEvent::Resize)
        place();
    if (object == shade && event->type() == QEvent::MouseButtonPress) {
        cancel();
        return true;
    }
    if (object != query && object != bindings)
        return false;
    if (event->type() == QEvent::FocusOut && mode != Task::Keyboard && mode != Task::Ignored) {
        dismiss();
        return false;
    }
    if (event->type() == QEvent::KeyRelease && cyclingFiles) {
        const auto *released = static_cast<QKeyEvent *>(event);
        // Control de Qt es la tecla principal, también para ⌘P en macOS.
        if (released->key() == Qt::Key_Control && !released->isAutoRepeat()) {
            cyclingFiles = false;
            accept();
            return true;
        }
    }
    if (event->type() != QEvent::KeyPress && event->type() != QEvent::ShortcutOverride)
        return false;
    auto *key = static_cast<QKeyEvent *>(event);
    if (mode == Task::Keyboard && tools->handle(key))
        return true;
    const bool cycle = mode == Task::Quick && key->key() == Qt::Key_P
        && key->modifiers() == Qt::ControlModifier;
    if (cycle && event->type() == QEvent::ShortcutOverride) {
        key->accept();
        return true;
    }
    if (mode == Task::Quick && (key->key() == Qt::Key_Return || key->key() == Qt::Key_Enter)
        && (key->modifiers() & ~Qt::KeypadModifier) == Qt::ControlModifier) {
        key->accept();
        if (event->type() == QEvent::KeyPress && !key->isAutoRepeat())
            accept(true);
        return true;
    }
    if (event->type() == QEvent::ShortcutOverride)
        return false;
    const bool closeTab = key->key() == Qt::Key_W && key->modifiers() == Qt::ControlModifier;
    if (key->key() == Qt::Key_Escape || (mode == Task::Keyboard && closeTab)) {
        cancel();
        return true;
    }
    if (object == bindings && key->matches(QKeySequence::Find)) {
        query->setFocus();
        query->selectAll();
        return true;
    }
    if (!cycle && key->key() != Qt::Key_Down && key->key() != Qt::Key_Up)
        return false;
    if (mode == Task::Keyboard) {
        const int count = bindings->topLevelItemCount();
        const int row = bindings->indexOfTopLevelItem(bindings->currentItem());
        if (count) {
            const int next = key->key() == Qt::Key_Down ? row + 1 : std::max(row, 0) - 1;
            bindings->setCurrentItem(bindings->topLevelItem((next + count) % count));
        }
        return true;
    }
    const int count = list->count();
    if (count && !(mode == Task::Quick && files->waiting())) {
        navigated = true;
        if (cycle)
            cyclingFiles = true;
        const int next = key->key() == Qt::Key_Up ? std::max(list->currentRow(), 0) - 1 : list->currentRow() + 1;
        list->setCurrentRow((next + count) % count);
        if (mode == Task::Quick)
            feedback.files(*list, poll->isActive());
        else if (mode == Task::Palette || indentationPicker(mode))
            feedback.commands(*list);
    }
    return true;
}
