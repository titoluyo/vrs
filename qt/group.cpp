#include "tab_close.h"
#include "tabs.h"
#include "group.h"
#include "controls.h"
#include "editor.h"
#include "window.h"
#include <QAccessible>
#include <QLabel>
#include <QDir>
#include <algorithm>
#include <utility>

Group::Group(Window &owner, vrs::Session &session, size_t group)
    : window(owner), model(session), identity(group), strip(new QWidget(this)),
      tabs(new Tabs(strip, group)), crumb(new QLabel(this)) {
    auto *column = arrange<QVBoxLayout>(this);
    auto *bar = arrange<QHBoxLayout>(strip);
    strip->setFixedHeight(32);
    strip->setObjectName("tabHeader");
    strip->setStyleSheet("#tabHeader, QTabBar {background:#2b2b2b;}"
                         "QToolButton {background:transparent;}");
    auto tabFont = font();
    tabFont.setPixelSize(13);
    tabs->setFont(tabFont);
    tabs->setFixedHeight(strip->height());
    bar->addWidget(tabs, 1);
    auto *split = tool(strip, "◫", tr("Dividir el editor"), 56);
    bar->addWidget(split);
    column->addWidget(strip);
    column->addWidget(crumb);
    crumb->setTextFormat(Qt::PlainText);
    crumb->setFixedHeight(22);
    crumb->setStyleSheet("background:#1f1f1f;color:#aaa;padding-left:20px");
    crumb->setMinimumWidth(0);
    crumb->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
    connect(split, &QToolButton::clicked, this, [this] {
        if (!isEnabled())
            return;
        window.tab(current->token(), vrs::TabAction::Split);
    });
    connect(tabs, &QTabBar::tabBarClicked, this, [this](int i) {
        if (i >= 0 && i < tabs->count())
            window.tab(tabs->tabData(i).toULongLong(), vrs::TabAction::Focus);
    });
    connect(tabs, &QTabBar::tabCloseRequested, this, [this](int i) {
        if (i >= 0 && i < tabs->count())
            window.tab(tabs->tabData(i).toULongLong(), vrs::TabAction::Close);
    });
    connect(tabs, &QTabBar::tabBarDoubleClicked, this, [this](int i) {
        if (i >= 0 && i < tabs->count())
            window.tab(tabs->tabData(i).toULongLong(), vrs::TabAction::Pin);
    });
}

void Group::updateTabs() {
    const auto items = model.group_tabs(identity);
    QSet<qulonglong> open;
    for (const auto &item : items)
        open.insert(item.token);
    tabs->retain(open);
    int i = 0;
    for (const auto &item : items) {
        const auto name = labelOf(item.name);
        const auto path = labelOf(item.path);
        tabs->bind(i, item.token);
        auto *close = static_cast<TabClose *>(tabs->tabButton(i, QTabBar::RightSide));
        if (!close) {
            close = new TabClose(tabs);
            tabs->setTabButton(i, QTabBar::RightSide, close);
            connect(close, &QToolButton::clicked, this, [this, token = item.token] {
                window.tab(token, vrs::TabAction::Close);
            });
        }
        close->setProperty("preview", item.preview);
        tabs->setTabToolTip(i, path);
        tabs->setLabel(i, name, labelOf(item.detail));
        close->sync(tabs->label(i), item.dirty, item.selected);
        if (item.selected) {
            currentPath = path;
            tabs->setCurrentIndex(i);
            const auto relative = path.isEmpty() ? name : QDir::fromNativeSeparators(path);
            crumb->setText("≡  " + QString(relative).replace("/", "  ›  "));
        }
        ++i;
    }
    offsets.removeIf([&open](QHash<qulonglong, EditorScroll>::iterator it) { return !open.contains(it.key()); });
    tabs->update();
}

void Group::retire(QWidget *container) {
    // Rust ya cerró la vista. El lector aún puede usar una interfaz
    // que obtuvo antes de Ctrl+W hasta que Qt destruya el grupo.
    if (current)
        current->retire();
    setEnabled(false);
    hide();
    setParent(container);
    tabs->retain({});
    offsets.clear();
    currentPath.clear();
    crumb->clear();
    for (auto *editor : std::as_const(inactive))
        editor->deleteLater();
    inactive.clear();
}

void Group::switchEditor(size_t token) {
    // El lector puede consultar una vista después de recibir ObjectHide.
    // Recuperar solo su identidad de Rust, incluso entre archivos homónimos.
    const auto found = std::find_if(inactive.begin(), inactive.end(),
        [token](const Editor *editor) { return editor->token() == token; });
    Editor *resume = nullptr;
    if (found != inactive.end()) {
        resume = *found;
        inactive.erase(found);
    }
    if (current) {
        offsets.insert(current->token(), current->scrollPosition());
        layout()->removeWidget(current);
        current->retire();
        // Una pestaña inactiva sigue en el árbol del grupo y no debe
        // confundirse con la activa. Una división cerrada sale del árbol.
        current->setAccessibleName({});
        inactive.append(current);
    }
    // Se descarta primero la menos reciente, sin conservar texto ni diseños.
    const int limit = QAccessible::isActive() ? 7 : 0;
    while (inactive.size() > limit)
        inactive.takeFirst()->deleteLater();

    current = resume ? resume : new Editor(window, model, token);
    if (resume)
        current->resume();
    layout()->addWidget(current);
    current->show();
}

void Group::sync(const vrs::Pane &pane, bool reveal, bool tick) {
    const bool changed = !current || current->token() != pane.token;
    if (changed)
        switchEditor(pane.token);
    if (!tick || changed) {
        strip->setVisible(!pane.blank);
        crumb->setVisible(!pane.blank);
        // La superficie inicial admite escritura, pero aún no hay pestaña
        // que el lector pueda seleccionar o cerrar.
        if (pane.blank) {
            tabs->retain({});
            offsets.clear();
            currentPath.clear();
            crumb->clear();
        } else {
            updateTabs();
        }
    }
    const auto accessible = tabs->editorName(tabs->currentIndex());
    if (accessible != current->accessibleName())
        current->setAccessibleName(accessible);
    current->sync(pane, reveal, tick);
    if (changed && !reveal && offsets.contains(pane.token))
        current->restoreScroll(offsets.value(pane.token));
}
