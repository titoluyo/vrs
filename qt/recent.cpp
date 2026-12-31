#include "recent.h"
#include "controls.h"
#include "tab_close.h"
#include "window.h"
#include <QAccessible>
#include <QDir>
#include <QFileInfo>
#include <algorithm>
#include <utility>

namespace {
enum Role { Token = Qt::UserRole, Modified };
}

RecentEditors::RecentEditors(Window &window, QWidget *parent)
    : QListWidget(parent), owner(window) {
    setObjectName("recents");
    setAccessibleName(tr("Editores recientes"));
    setFocusPolicy(Qt::NoFocus);
    // Agrupar la repetición de Tab sin cambiar el foco del editor.
    feedback.setSingleShot(true);
    feedback.setInterval(220);
    connect(&feedback, &QTimer::timeout, this, &RecentEditors::announce);
    cleanup.setSingleShot(true);
    cleanup.setInterval(1000);
    connect(&cleanup, &QTimer::timeout, this, [this] {
        for (auto *button : std::as_const(retired))
            button->deleteLater();
        retired.clear();
    });
    setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    setMouseTracking(true);
    setStyleSheet(R"(
        #recents {background:#222; border:1px solid #333;border-radius:8px; padding:4px 6px 8px;}
        #recents::item {padding-left:14px; padding-right:26px; height:22px; background:#222;}
        #recents::item:hover {background:#303030; border-radius:4px;}
        #recents::item:selected {color:white;background:#04395e;border:1px solid #0078d4;border-radius:4px;}
    )");
    connect(this, &QListWidget::itemClicked, this, [&window](QListWidgetItem *item) {
        window.tab(item->data(Token).toULongLong(), vrs::TabAction::Focus);
    });
    connect(this, &QListWidget::itemEntered, this, [this](QListWidgetItem *item) {
        place(hovered, item == currentItem() ? nullptr : item);
    });
    connect(this, &QAbstractItemView::viewportEntered, this, [this] { place(hovered, nullptr); });
    hide();
}

// Solo las dos filas activas necesitan botones. Una acción de accesibilidad
// pendiente debe conservar su destino incluso al cambiar la selección.
void RecentEditors::place(CloseButton &control, QListWidgetItem *item) {
    const auto rect = item ? visualItemRect(item) : QRect();
    const bool visible = item && rect.intersects(viewport()->rect());
    const auto token = visible ? item->data(Token).toULongLong() : 0;
    auto &button = control.widget;
    if (button && (!visible || control.token != token)) {
        retire(button);
        button = nullptr;
    }
    if (!visible)
        return;
    if (!button) {
        control.token = token;
        button = new TabClose(viewport());
        button->setObjectName(control.name);
        connect(button, &QToolButton::clicked, this, [this, token] {
            owner.tab(token, vrs::TabAction::CloseRecent);
        });
    }
    button->sync(item->data(Qt::AccessibleTextRole).toString(), item->data(Modified).toBool(), true);
    button->move(viewport()->width() - 24, rect.center().y() - 9);
    button->show();
}

void RecentEditors::retire(TabClose *button) {
    button->setEnabled(false);
    button->setDown(false);
    button->hide();
    button->setObjectName({});
    if (!QAccessible::isActive()) {
        button->deleteLater();
        return;
    }
    // AT-SPI consulta botones ya ocultos durante una ráfaga. Conservar solo
    // las últimas referencias hasta una pausa, incluso si hay miles de vistas.
    constexpr int maxRetired = 32;
    if (retired.size() == maxRetired)
        retired.takeFirst()->deleteLater();
    retired.append(button);
    cleanup.start();
}

void RecentEditors::updateButtons() {
    place(selected, currentItem());
    auto *item = viewport()->underMouse() ? itemAt(viewport()->mapFromGlobal(QCursor::pos())) : nullptr;
    place(hovered, item == currentItem() ? nullptr : item);
}

void RecentEditors::scrollContentsBy(int dx, int dy) {
    QListWidget::scrollContentsBy(dx, dy);
    updateButtons();
}

void RecentEditors::leaveEvent(QEvent *event) {
    QListWidget::leaveEvent(event);
    place(hovered, nullptr);
}

void RecentEditors::announce() {
    const auto *row = currentItem();
    if (!isVisible() || !row || !QAccessible::isActive())
        return;
    const auto path = row->data(Qt::AccessibleTextRole).toString();
    const auto pattern = row->data(Modified).toBool()
        ? tr("%1 of %2, %3, unsaved changes") : tr("%1 of %2, %3");
    const auto message = pattern.arg(currentRow() + 1).arg(count()).arg(path);
#if QT_VERSION >= QT_VERSION_CHECK(6, 8, 0)
    QAccessibleAnnouncementEvent event(this, message);
    QAccessible::updateAccessibility(&event);
#else
    setAccessibleDescription(message);
#endif
}

void RecentEditors::sync(const rust::Vec<vrs::Tab> &items) {
    feedback.stop();
    if (items.empty()) {
        place(selected, nullptr);
        place(hovered, nullptr);
        hide();
        return;
    }
    // Una fila que cambia de destino invalida la pulsación iniciada sobre ella.
    bool changed = size_t(count()) != items.size();
    for (int i = 0; !changed && i < count(); ++i)
        changed = item(i)->data(Token).toULongLong() != items[size_t(i)].token;
    if (changed) {
        selectionModel()->reset();
        clear();
    }
    const int w = std::min(602, parentWidget()->width() - 16);
    setGeometry((parentWidget()->width() - w) / 2, 6, w,
                std::min(parentWidget()->height() - 20, 18 + 22 * int(items.size())));
    QListWidgetItem *highlight = nullptr;
    // Al recorrer la lista solo cambia la selección. No destruir los objetos
    // accesibles mientras el lector procesa la pulsación anterior.
    int i = 0;
    for (const auto &entry : items) {
        const auto path = labelOf(entry.path);
        const auto dir = path.isEmpty() ? QStringLiteral(".") : QFileInfo(path).path();
        const auto suffix = dir == "." ? QString() : "  " + dir;
        const auto name = labelOf(entry.name);
        auto *row = changed ? new QListWidgetItem(this) : item(i);
        ++i;
        row->setText("≡  " + name + suffix);
        row->setData(Token, qulonglong(entry.token));
        row->setData(Qt::AccessibleTextRole, path.isEmpty() ? name : QDir::toNativeSeparators(path));
        row->setData(Modified, entry.dirty);
        if (entry.selected)
            highlight = row;
    }
    show();
    raise();
    setCurrentItem(highlight);
    if (changed)
        doItemsLayout();
    if (highlight) {
        scrollToItem(highlight);
        if (QAccessible::isActive())
            feedback.start();
    }
    updateButtons();
}
