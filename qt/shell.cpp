#include "shell.h"
#include "group_scroll.h"
#include "reading.h"
#include "window.h"
#include "controls.h"
#include "explorer.h"
#include "recent.h"
#include <QAccessible>
#include <QLabel>
#include <QListWidget>
#include "title_bar.h"
#include <QSplitter>
#include <QSettings>
#include <QStackedWidget>
#include "extensions.h"
#include <algorithm>

namespace {
constexpr auto sideKey = "workbench/sideBarLocation";

QWidget *section(QWidget *parent, const QString &title, QVBoxLayout *&body, QHBoxLayout *&row) {
    auto *view = new QWidget(parent);
    body = arrange<QVBoxLayout>(view);
    auto *bar = new QWidget(view);
    bar->setFixedHeight(32);
    bar->setStyleSheet("background:#2b2b2b;");
    row = arrange<QHBoxLayout>(bar);
    auto *caption = new QLabel(title, bar);
    decorative(caption);
    caption->setStyleSheet("background:#181818; padding:0 16px;");
    row->addWidget(caption);
    row->addStretch();
    body->addWidget(bar);
    return view;
}

QToolButton *closeButton(QHBoxLayout *row) {
    auto *close = tool(row->parentWidget(), "×", QObject::tr("Cerrar panel"), 32);
    row->addWidget(close);
    return close;
}
}

Shell::Shell(Window &window, vrs::Session &session, QSettings *settings)
    : preferences(settings), explorer(new Explorer(window)), columns(new QSplitter(this)),
      editors(new QSplitter(this)), strip(new GroupScroll(editors)),
      recent(new RecentEditors(window, this)), title(new TitleBar(window, *this)) {
    setObjectName("shell");
    auto uiFont = font();
    uiFont.setPixelSize(13);
    setFont(uiFont);
    setStyleSheet(R"(
        QWidget {background:#181818;color:#ccc;}
        QMenuBar, QMenu, QToolButton, QLabel, QListView {font-size:13px;}
        QMenuBar::item {padding: 7px;}
        QToolButton {border:none; background:transparent; padding:3px;}
        QToolButton:hover, QMenuBar::item:selected {background:#333; border-radius:4px;}
        QToolButton:disabled {color:#888;}
        QMenu {border:1px solid #454545;}
        QMenu::item {padding:4px 24px;}
        QMenu::item:selected {background:#04395e;}
        QSplitter::handle {background:#181818;}
        QSplitter::handle:hover {background:#0078d4;}
        #explorer {border:1px solid #2b2b2b; border-radius:7px;}
        QScrollBar {background:#1f1f1f;width:14px;height:14px;}
        QScrollBar::handle {background:#424242; min-height:20px; min-width:20px;}
        QScrollBar::add-line, QScrollBar::sub-line {width:0;height:0;}
        QScrollBar::add-page, QScrollBar::sub-page {background:none;}
    )");
    auto *layout = arrange<QVBoxLayout>(this);
    layout->addWidget(title);
    mainRow = new QHBoxLayout;
    mainRow->setSpacing(0);
    mainRow->setContentsMargins(4, 0, 4, 0);
    mainRow->addWidget(activityBar(window));
    mainRow->addWidget(columns, 1);
    layout->addLayout(mainRow, 1);

    center = new QSplitter(Qt::Vertical);
    sideViews = new QStackedWidget(columns);
    sideViews->addWidget(explorer);
    extensions = new Extensions(window, session);
    sideViews->addWidget(extensions);
    connect(sideViews, &QStackedWidget::currentChanged, this, &Shell::syncActivity);
    syncActivity();
    columns->addWidget(sideViews);
    columns->addWidget(center);
    center->addWidget(strip);
    QVBoxLayout *body;
    QHBoxLayout *tools;
    panel = section(this, "Problems", body, tools);
    panel->setFocusPolicy(Qt::ClickFocus);
    panel->setAccessibleName(tr("Problemas"));
    panel->installEventFilter(&window);
    maximize = tool(tools->parentWidget(), "⛶", tr("Maximizar panel"), 28);
    maximize->setObjectName("maximizePanel");
    tools->addWidget(maximize);
    connect(maximize, &QToolButton::clicked, &window, [&window] {
        window.command("workbench.action.toggleMaximizedPanel");
    });
    auto *close = closeButton(tools);
    close->setObjectName("closePanel");
    connect(close, &QToolButton::clicked, this, &Shell::togglePanel);
    info = new QLabel(tr("No diagnostics available."), panel);
    decorative(info);
    info->setMargin(14);
    body->addWidget(info, 1, Qt::AlignTop);
    center->addWidget(panel);
    panel->setObjectName("panel");
    panel->resize(200, 258);
    panel->hide();
    secondary = section(this, "Chat", body, tools);
    auto *dismiss = closeButton(tools);
    dismiss->setObjectName("closeSecondary");
    dismiss->setAccessibleName(tr("Cerrar barra lateral secundaria"));
    dismiss->setToolTip(dismiss->accessibleName());
    connect(dismiss, &QToolButton::clicked, this, &Shell::toggleSecondary);
    auto *message = new QLabel(tr("Chat is unavailable in VRS."), secondary);
    message->setAlignment(Qt::AlignCenter);
    message->setWordWrap(true);
    decorative(message);
    message->setStyleSheet("color:#aaa;");
    body->addWidget(message, 1);
    columns->addWidget(secondary);
    title->observePanels(sideViews, panel, secondary);
    columns->setObjectName("workbenchColumns");
    connect(columns, &QSplitter::splitterMoved, this, [this] {
        if (!sideViews->isHidden())
            primaryWidth = sideViews->width();
        if (!secondary->isHidden())
            secondaryWidth = secondary->width();
    });
    editors->setContentsMargins(1, 0, 1, 0);
    for (auto *splitter : {columns, center, editors}) {
        readInOrder(splitter);
        splitter->setChildrenCollapsible(false);
        splitter->setHandleWidth(splitter == editors ? 0 : 4);
    }
    columns->setStretchFactor(1, 1);
    center->setStretchFactor(0, 1);
    if (preferences && preferences->value(sideKey).toString() == "right")
        positionSide(true);
}

void Shell::toggleSecondary() {
    const bool show = columns->isHidden() || secondary->isHidden();
    restorePanel();
    secondary->setVisible(show);
    fitColumns();
#if QT_VERSION >= QT_VERSION_CHECK(6, 8, 0)
    if (QAccessible::isActive()) {
        QAccessibleAnnouncementEvent event(this, show ? tr("Barra lateral secundaria visible")
                                                       : tr("Barra lateral secundaria oculta"));
        QAccessible::updateAccessibility(&event);
    }
#endif
}

void Shell::resizeEvent(QResizeEvent *event) {
    QWidget::resizeEvent(event);
    initialized = true;
    fitColumns();
    recent->move((width() - recent->width()) / 2, 6);
}

void Shell::fitColumns() {
    if (!initialized || columns->isHidden())
        return;
    const bool primary = !sideViews->isHidden();
    const bool auxiliary = !secondary->isHidden();
    const int available = columns->contentsRect().width()
                          - columns->handleWidth() * (int(primary) + int(auxiliary));
    // Al estrechar, cede primero el editor, después el explorador y por
    // último la barra secundaria. Al ampliar, solo crece el centro.
    const int preferredGroups = strip->preferredWidth();
    const int reserve = std::max({216, center->minimumSizeHint().width(), preferredGroups});
    int remaining = available;
    const auto fit = [&](QWidget *view, int &width, int minimum, int other) {
        if (view->isHidden())
            return;
        // Si se arrastró por debajo del umbral, conservar el ancho elegido.
        const int limit = remaining - reserve - other;
        const int preferred = std::clamp(limit, std::min(minimum, width), width);
        width = std::max(view->minimumSizeHint().width(), preferred);
        remaining -= width;
    };
    fit(sideViews, primaryWidth, 170, auxiliary ? secondaryWidth : 0);
    fit(secondary, secondaryWidth, 162, 0);
    // Por debajo de los anchos preferidos, ceder solo el espacio necesario
    // para mostrar dos grupos completos cuando quepan. Conservar las preferencias.
    int side = primaryWidth;
    int extra = secondaryWidth;
    if (remaining < preferredGroups) {
        const auto shrink = [&](QWidget *view, int &width) {
            if (!view->isHidden()) {
                const int amount = std::min(preferredGroups - remaining,
                                            width - view->minimumSizeHint().width());
                width -= amount;
                remaining += amount;
            }
        };
        shrink(secondary, extra);
        shrink(sideViews, side);
    }
    QList<int> sizes{side, std::max(1, remaining), extra};
    if (columns->indexOf(sideViews) != 0)
        std::swap(sizes.first(), sizes.last());
    columns->setSizes(sizes);
}

void Shell::project(vrs::Tree tree) {
    restorePanel();
    sideViews->setCurrentWidget(explorer);
    explorer->reset(std::move(tree));
    title->setProject(explorer->root());
    if (sideViews->isHidden())
        toggleSide();
}

QString Shell::root() const { return explorer->root(); }
void Shell::showCurrent(vrs::Session &session, const QString &path) {
    // Solo el arranque con archivos sueltos cambia la distribución inicial.
    if (!initialized && !path.isEmpty() && root().isEmpty() && !sideViews->isHidden())
        toggleSide();
    explorer->sync(session);
}
void Shell::showExtensions() {
    restorePanel();
    if (sideViews->isHidden())
        toggleSide();
    sideViews->setCurrentWidget(extensions);
    extensions->focusFilter();
}

bool Shell::extensionControl(const QWidget *control) const {
    return control && extensions->isAncestorOf(control);
}

void Shell::syncExtensions(const QString &language, uint64_t version) {
    extensions->sync(language, version);
}

void Shell::dockSearch(QWidget *widget, bool project) {
    if (project) {
        if (sideViews->indexOf(widget) < 0)
            sideViews->addWidget(widget);
        sideViews->setCurrentWidget(widget);
        if (sideViews->isHidden())
            toggleSide();
    } else if (sideViews->indexOf(widget) >= 0) {
        if (sideViews->currentWidget() == widget)
            sideViews->setCurrentWidget(explorer);
        sideViews->removeWidget(widget);
        widget->setParent(this);
    }
}

QToolButton *Shell::activeButton() const {
    // El panel maximizado oculta las columnas sin perder la última vista lateral.
    if (!primaryVisible())
        return nullptr;
    auto *view = sideViews->currentWidget();
    return view == explorer ? filesButton : view == extensions ? extensionsButton : searchButton;
}

void Shell::syncActivity() {
    filesButton->parentWidget()->update();
    const auto *active = activeButton();
    for (auto *button : {filesButton, searchButton, extensionsButton})
        button->setChecked(button == active);
}

void Shell::showExplorer() {
    restorePanel();
    sideViews->setCurrentWidget(explorer);
    if (sideViews->isHidden())
        toggleSide();
    explorer->focusTree();
}

void Shell::toggleSide() {
    const bool show = !primaryVisible();
    restorePanel();
    sideViews->setVisible(show);
    syncActivity();
    sideMargins();
}

void Shell::sideMargins() {
    const int margin = sideViews->isHidden() ? 4 : 0;
    const bool left = columns->indexOf(sideViews) == 0;
    columns->setContentsMargins(left ? margin : 0, 0, left ? 0 : margin, 0);
    fitColumns();
}

bool Shell::primaryVisible() const {
    return !columns->isHidden() && !sideViews->isHidden();
}

void Shell::focusSide() {
    if (!primaryVisible())
        toggleSide();
    auto *view = sideViews->currentWidget();
    if (view == explorer)
        explorer->focusTree();
    else if (view == extensions)
        extensions->focusFilter();
    else
        view->setFocus();
}

void Shell::closeSide() {
    if (primaryVisible())
        toggleSide();
}

bool Shell::moveSide() {
    const bool toRight = columns->indexOf(sideViews) == 0;
    positionSide(toRight);
    // Solo una acción explícita escribe. Cerrar otra ventana no revierte la preferencia.
    if (!preferences)
        return true;
    if (preferences->status() != QSettings::NoError)
        return false;
    preferences->setValue(sideKey, toRight ? QStringLiteral("right") : QStringLiteral("left"));
    preferences->sync();
    return preferences->status() == QSettings::NoError;
}

void Shell::positionSide(bool toRight) {
    // Reordenar las vistas existentes conserva las consultas, las pestañas y
    // el ancho elegido por el usuario. No invertir la dirección del texto.
    columns->insertWidget(0, toRight ? secondary : sideViews);
    columns->insertWidget(1, center);
    readInOrder(columns);
    mainRow->setDirection(toRight ? QBoxLayout::RightToLeft : QBoxLayout::LeftToRight);
    title->swapSides(toRight);
    filesButton->parentWidget()->update();
    sideMargins();
}

void Shell::installProblems(QListWidget *list) {
    issues = list;
    panel->layout()->addWidget(issues);
    issues->hide();
}

void Shell::problems(bool hasProblems) {
    const bool first = hasProblems && issues->isHidden();
    info->setVisible(!hasProblems);
    issues->setVisible(hasProblems);
    if (first && panel->isHidden())
        togglePanel();
}

void Shell::focusActive(QWidget &editor) {
    // Escape en la paleta debe devolver el teclado a una superficie visible.
    if (columns->isHidden())
        panel->setFocus();
    else {
        editor.setFocus();
        if (strip->reveal(editor) && strip->width() < strip->preferredWidth())
            fitColumns();
    }
}

void Shell::togglePanel() {
    restorePanel();
    if (!panel->isHidden()) {
        panel->hide();
        return;
    }
    panel->show();
    if (!panelSized) {
        center->setSizes({std::max(1, center->height() - 262), 258});
        panelSized = true;
    }
}

// Al ampliar se mueve solo el panel. La jerarquía de grupos, con sus
// selecciones, desplazamientos y anchos laterales, permanece intacta.
void Shell::toggleMaximizedPanel() {
    if (columns->isHidden()) {
        restorePanel();
        return;
    }
    if (panel->isHidden())
        togglePanel();
    priorFocus = window()->focusWidget();
    panelHeight = panel->height();
    panel->setParent(this);
    mainRow->addWidget(panel, 1);
    columns->hide();
    syncActivity();
    maximize->setToolTip(tr("Restaurar panel"));
    maximize->setAccessibleName(maximize->toolTip());
    panel->show();
    panel->setFocus();
}

void Shell::restorePanel() {
    if (!columns->isHidden())
        return;
    mainRow->removeWidget(panel);
    center->addWidget(panel);
    columns->show();
    fitColumns();
    syncActivity();
    panel->show();
    center->setSizes({std::max(1, center->height() - panelHeight - center->handleWidth()), panelHeight});
    maximize->setToolTip(tr("Maximizar panel"));
    maximize->setAccessibleName(maximize->toolTip());
    if (priorFocus && priorFocus->isVisible())
        priorFocus->setFocus();
    priorFocus.clear();
}

void Shell::cycle(const rust::Vec<vrs::Tab> &items) {
    recent->sync(items);
}
