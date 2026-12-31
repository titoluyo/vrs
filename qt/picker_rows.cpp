#include "picker_rows.h"
#include <QEvent>
#include <QListWidget>
#include <QScrollBar>
#include <QToolButton>

PickerRows::PickerRows(QListWidget *view, QToolButton *current, QToolButton *underMouse,
                       const QString &name, const QString &hint, const std::function<void()> &activate)
    // El delegado debe desaparecer con el viewport antes del último reinicio del modelo.
    // Los botones pertenecen al selector para que AT-SPI los enumere fuera de la lista.
    : QStyledItemDelegate(view->viewport()), list(view), primary{current, underMouse, name} {
    setup(primary, hint, [this, activate](int row) {
        list->setCurrentRow(row);
        activate();
    });
    list->setMouseTracking(true);
    list->installEventFilter(this);
    list->viewport()->installEventFilter(this);
    connect(list, &QListWidget::currentRowChanged, this, &PickerRows::refreshButtons);
    connect(list->verticalScrollBar(), &QScrollBar::valueChanged, this, &PickerRows::refreshButtons);
    connect(list, &QListWidget::itemEntered, this, [this](QListWidgetItem *item) {
        place(false, item == list->currentItem() ? nullptr : item);
    });
    connect(list, &QAbstractItemView::viewportEntered, this, [this] { place(false, nullptr); });
    connect(list->model(), &QAbstractItemModel::modelAboutToBeReset, this, [this] {
        place(true, nullptr);
        place(false, nullptr);
    });
}

void PickerRows::addTrailingAction(const QString &name, const QString &hint,
                                   const std::function<void(int)> &activate) {
    trailing = {new QToolButton(list->parentWidget()), new QToolButton(list->parentWidget()), name};
    for (auto *button : {trailing.selected, trailing.hovered})
        button->setText(QStringLiteral("×"));
    setup(trailing, hint, activate);
}

void PickerRows::setup(const Buttons &buttons, const QString &hint,
                       const std::function<void(int)> &activate) {
    buttons.hovered->installEventFilter(this);
    for (auto *button : {buttons.selected, buttons.hovered}) {
        button->hide();
        button->setFocusPolicy(Qt::NoFocus);
        button->setFixedSize(20, 20);
        button->setToolTip(hint);
        button->setStyleSheet("QToolButton {border:none;background:transparent;border-radius:4px;}"
                              "QToolButton:hover {background:rgba(255,255,255,34);}");
        connect(button, &QToolButton::clicked, this, [this, button, activate] {
            const auto index = button->property("target").value<QPersistentModelIndex>();
            if (button->isVisible() && index.isValid() && list->itemDelegate() == this) {
                activate(index.row());
            }
        });
    }
}

void PickerRows::place(bool current, QListWidgetItem *item) {
    position(current ? primary.selected : primary.hovered, item, primary.accessible, trailingVisible ? 48 : 24);
    if (trailing.selected)
        position(current ? trailing.selected : trailing.hovered,
                 trailingVisible ? item : nullptr, trailing.accessible, 24);
}

// Una pulsación iniciada antes de un cambio de lote nunca debe terminar
// sobre el resultado que ocupe la misma fila después.
void PickerRows::position(QToolButton *button, QListWidgetItem *item, const QString &name, int offset) {
    auto *viewport = list->viewport();
    const auto row = item ? list->visualItemRect(item) : QRect();
    const QPoint pos(viewport->width() - offset, row.center().y() - 9);
    if (!item || !item->data(Qt::UserRole).isValid() || list->itemDelegate() != this ||
        !viewport->rect().contains(QRect(pos, button->size()))) {
        button->setDown(false);
        button->hide();
        button->setProperty("target", QVariant());
        return;
    }
    const QPersistentModelIndex index(list->indexFromItem(item));
    if (index != button->property("target").value<QPersistentModelIndex>())
        button->setDown(false);
    button->setProperty("target", QVariant::fromValue(index));
    button->setAccessibleName(name.arg(item->text()));
    button->move(viewport->mapTo(button->parentWidget(), pos));
    button->show();
}

bool PickerRows::pointed(const QModelIndex &index) const {
    return primary.hovered->isVisible()
        && primary.hovered->property("target").value<QPersistentModelIndex>() == index;
}

void PickerRows::refreshButtons() {
    place(true, list->currentItem());
    auto *viewport = list->viewport();
    // Al abrir o filtrar bajo un puntero quieto, el viewport aún puede
    // no haber recibido Enter. La ventana ya conoce la posición.
    const bool pointing = list->window()->underMouse() || viewport->underMouse() || primary.hovered->underMouse()
        || (trailing.hovered && trailing.hovered->underMouse());
    const auto pos = viewport->mapFromGlobal(QCursor::pos());
    auto *item = pointing && viewport->rect().contains(pos) ? list->itemAt(pos) : nullptr;
    place(false, item == list->currentItem() ? nullptr : item);
}

bool PickerRows::eventFilter(QObject *object, QEvent *event) {
    if (object == primary.hovered || object == trailing.hovered) {
        if (event->type() == QEvent::Leave) {
            refreshButtons();
            list->viewport()->update();
        }
        return false;
    }
    if (object == list) {
        if (event->type() == QEvent::Move)
            refreshButtons();
        return false;
    }
    if (object == list->viewport()) {
        if (event->type() == QEvent::Resize || event->type() == QEvent::Show || event->type() == QEvent::Enter)
            refreshButtons();
        else if (event->type() == QEvent::Leave) {
            const auto over = [](QToolButton *button) {
                return button && button->isVisible()
                    && button->rect().contains(button->mapFromGlobal(QCursor::pos()));
            };
            if (!over(primary.hovered) && !over(trailing.hovered))
                place(false, nullptr);
        }
        return false;
    }
    return QStyledItemDelegate::eventFilter(object, event);
}

void PickerRows::cancelPress() {
    for (auto *button : {primary.selected, primary.hovered, trailing.selected, trailing.hovered})
        if (button)
            button->setDown(false);
}
