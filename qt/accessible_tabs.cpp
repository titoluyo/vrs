#include "tabs.h"
#include "tab_close.h"
#include "reading.h"
#include <QAccessibleWidget>

// El objeto que Qt registra debe seguir a la vista, incluso si se cierra
// una pestaña a su izquierda y cambia el índice que ocupa en QTabBar.
class TabItem final : public QObject {
public:
    explicit TabItem(Tabs *bar) : QObject(bar) {}
    Tabs *tabs() const { return static_cast<Tabs *>(parent()); }
    int index = -1;
    bool closing = false;
    QPointer<QWidget> retiredClose;
};

void Tabs::bind(int index, qulonglong token) {
    auto *&entry = items[token];
    if (!entry) {
        insertTab(index, QString());
        entry = new TabItem(this);
    } else if (tabData(index).toULongLong() != token) {
        // Los cierres anteriores pueden haber desplazado el índice guardado.
        for (int from = index + 1; from < count(); ++from) {
            if (tabData(from).toULongLong() == token) {
                moveTab(from, index);
                break;
            }
        }
    }
    entry->index = index;
    setTabData(index, token);
}

void Tabs::retain(const QSet<qulonglong> &open) {
    for (int i = count() - 1; i >= 0; --i) {
        const auto token = tabData(i).toULongLong();
        if (open.contains(token))
            continue;

        // Invalidar el destino antes de notificar al lector o mover otra
        // pestaña a este índice. La × tampoco puede aceptar más acciones.
        auto *entry = items.value(token);
        entry->closing = true;
        auto *button = tabButton(i, RightSide);
        button->setEnabled(false);

        // Orca puede consultar la pestaña retirada tras cambiar la selección.
        // Conservar solo la última identidad, sin texto ni acceso al documento.
        if (retired) {
            if (retired->retiredClose)
                retired->retiredClose->deleteLater();
            retired->deleteLater();
        }
        retired = QAccessible::isActive() ? entry : nullptr;
        if (retired) {
            // removeTab destruiría la × que Orca sigue consultando.
            // Separarla de la fila sin que pueda cerrar otra vista.
            setTabButton(i, RightSide, nullptr);
            button->setAccessibleName({});
            button->setAccessibleDescription({});
            button->setToolTip({});
            button->setProperty("detail", {});
            entry->retiredClose = button;
            // Durante el aviso Qt consulta la barra y la posición anterior.
            // Quitar primero la entrada cero también invalidaría al padre.
            QAccessibleEvent removed(entry, QAccessible::ObjectDestroyed);
            QAccessible::updateAccessibility(&removed);
        } else {
            entry->deleteLater();
        }
        entry->index = -1;
        items.remove(token);
        removeTab(i);
    }
}

QObject *Tabs::item(int index) const {
    const auto data = tabData(index);
    return data.isValid() ? items.value(data.toULongLong()) : nullptr;
}

namespace {
class AccessibleTab final : public QAccessibleObject, public QAccessibleActionInterface {
public:
    explicit AccessibleTab(TabItem *tab) : QAccessibleObject(tab) {}
    QAccessible::Role role() const override { return QAccessible::PageTab; }
    QAccessibleInterface *parent() const override {
        return QAccessible::queryAccessibleInterface(tabs());
    }
    QWindow *window() const override { return tabs()->window()->windowHandle(); }
    int childCount() const override { return 0; }
    int indexOfChild(const QAccessibleInterface *) const override { return -1; }
    QAccessibleInterface *child(int) const override { return nullptr; }
    QRect rect() const override {
        if (!attached() || !tabs()->isVisible())
            return {};
        const auto box = tabs()->tabRect(index()).intersected(tabs()->tabArea());
        return QRect(tabs()->mapToGlobal(box.topLeft()), box.size());
    }
    QAccessible::State state() const override {
        QAccessible::State result;
        if (!attached()) {
            result.disabled = true;
            result.invisible = true;
            return result;
        }
        result.selectable = true;
        result.selected = tabs()->currentIndex() == index();
        result.disabled = !tabs()->isEnabled() || !tabs()->isTabEnabled(index());
        result.invisible = !tabs()->isVisible() || !tabs()->isTabVisible(index());
        result.offscreen = !result.invisible && (rect().isEmpty() || scrolledAway(tabs()));
        return result;
    }
    QString text(QAccessible::Text kind) const override {
        if (!attached())
            return {};
        if (kind == QAccessible::Name)
            return tabs()->editorName(index());
        if (kind == QAccessible::Description) {
            const auto *close = tabs()->tabButton(index(), QTabBar::RightSide);
            return close ? close->accessibleDescription() : QString();
        }
        if (kind == QAccessible::Help)
            return tabs()->tabToolTip(index());
        return {};
    }
    void *interface_cast(QAccessible::InterfaceType type) override {
        if (type == QAccessible::ActionInterface)
            return static_cast<QAccessibleActionInterface *>(this);
        return QAccessibleObject::interface_cast(type);
    }
    QStringList actionNames() const override {
        return attached() ? QStringList{pressAction()} : QStringList{};
    }
    QStringList keyBindingsForAction(const QString &) const override { return {}; }
    void doAction(const QString &action) override {
        if (action != pressAction() || !attached())
            return;
        const auto current = state();
        if (!current.disabled && !current.invisible)
            tabs()->tabBarClicked(index());
    }

private:
    bool attached() const {
        return isValid() && !entry()->closing && index() >= 0 && tabs()->item(index()) == object();
    }
    TabItem *entry() const { return static_cast<TabItem *>(object()); }
    Tabs *tabs() const { return entry()->tabs(); }
    int index() const { return entry()->index; }
};

// QToolButton anuncia su rectángulo completo incluso fuera de la barra.
class AccessibleClose final : public QAccessibleWidget {
public:
    explicit AccessibleClose(TabClose *close) : QAccessibleWidget(close, QAccessible::Button) {}
    QRect rect() const override {
        if (!widget()->isVisible())
            return {};
        const auto box = button()->visibleBox();
        return QRect(widget()->mapToGlobal(box.topLeft()), box.size());
    }
    QAccessible::State state() const override {
        auto result = QAccessibleWidget::state();
        result.offscreen = !result.invisible && (rect().isEmpty() || scrolledAway(widget()));
        result.pressed = button()->isDown();
        return result;
    }
    QStringList actionNames() const override {
        return widget()->isEnabled() ? QStringList{pressAction()} : QStringList{};
    }
    void doAction(const QString &action) override {
        if (action == pressAction() && widget()->isEnabled() && !rect().isEmpty())
            button()->click();
    }

private:
    TabClose *button() const { return static_cast<TabClose *>(widget()); }
};

class AccessibleTabs final : public QAccessibleWidget, public QAccessibleSelectionInterface {
public:
    explicit AccessibleTabs(Tabs *bar) : QAccessibleWidget(bar, QAccessible::PageTabList) {}
    bool isValid() const override {
        // QTabBar selecciona automáticamente la primera fila en addTab,
        // antes de que pueda resolverse la vista o activarse por su ID.
        return QAccessibleWidget::isValid() && (tabs()->count() == 0 || tabs()->item(0));
    }
    int childCount() const override { return tabs()->count() + QAccessibleWidget::childCount(); }
    QAccessibleInterface *child(int i) const override {
        if (i < 0)
            return nullptr;
        if (i < tabs()->count())
            return QAccessible::queryAccessibleInterface(tabs()->item(i));
        return QAccessibleWidget::child(i - tabs()->count());
    }
    int indexOfChild(const QAccessibleInterface *item) const override {
        if (!item)
            return -1;
        if (auto *tab = dynamic_cast<TabItem *>(item->object()))
            return tab->tabs() == tabs() ? tab->index : -1;
        const auto i = QAccessibleWidget::indexOfChild(item);
        return i < 0 ? -1 : tabs()->count() + i;
    }
    QAccessibleInterface *childAt(int x, int y) const override {
        const auto point = tabs()->mapFromGlobal(QPoint(x, y));
        if (!tabs()->rect().contains(point))
            return nullptr;
        // QWidget::childAt incluye la parte recortada del cierre y depende
        // del orden de apilamiento. Las flechas reservan su propia zona.
        if (auto *button = tabs()->scrollButtonAt(point))
            return QAccessible::queryAccessibleInterface(button);
        if (!tabs()->tabArea().contains(point))
            return nullptr;
        if (auto *control = tabs()->childAt(point))
            return QAccessible::queryAccessibleInterface(control);
        return child(tabs()->tabAt(point));
    }
    void *interface_cast(QAccessible::InterfaceType type) override {
        if (type == QAccessible::SelectionInterface)
            return static_cast<QAccessibleSelectionInterface *>(this);
        return QAccessibleWidget::interface_cast(type);
    }
    int selectedItemCount() const override { return selectedTab() ? 1 : 0; }
    QList<QAccessibleInterface *> selectedItems() const override {
        if (auto *current = selectedTab())
            return {current};
        return {};
    }
    bool select(QAccessibleInterface *item) override {
        const auto i = indexOfChild(item);
        if (i < 0 || i >= tabs()->count() || item != child(i) ||
            !item->state().selectable || !item->actionInterface())
            return false;
        item->actionInterface()->doAction(QAccessibleActionInterface::pressAction());
        return tabs()->currentIndex() == i;
    }
    bool unselect(QAccessibleInterface *) override { return false; }
    bool selectAll() override { return false; }
    bool clear() override { return false; }

private:
    QAccessibleInterface *selectedTab() const {
        auto *current = child(tabs()->currentIndex());
        return current && current->state().selected ? current : nullptr;
    }
    Tabs *tabs() const { return static_cast<Tabs *>(widget()); }
};
}

void Tabs::installAccessibility() {
    static const bool registered = [] {
        QAccessible::installFactory([](const QString &, QObject *object) -> QAccessibleInterface * {
            if (auto *bar = dynamic_cast<Tabs *>(object))
                return new AccessibleTabs(bar);
            if (auto *close = dynamic_cast<TabClose *>(object);
                close && dynamic_cast<Tabs *>(close->parentWidget()))
                return new AccessibleClose(close);
            if (auto *tab = dynamic_cast<TabItem *>(object))
                return new AccessibleTab(tab);
            return nullptr;
        });
        return true;
    }();
    Q_UNUSED(registered);
}
