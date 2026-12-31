#include "title_bar.h"
#include "controls.h"
#include "window.h"
#include "shell.h"
#include <QEvent>
#include <QGuiApplication>
#include <QMenu>
#include <QMenuBar>
#include <QPainter>
#include <QPushButton>
#include <QSignalBlocker>
#include <algorithm>

namespace {
#ifdef Q_OS_LINUX
constexpr int menuStart = 34;
#else
constexpr int menuStart = 36;
#endif

// El relleno indica la zona visible. El contorno se conserva al ocultarla.
QPixmap panelGlyph(Qt::Edge edge, bool visible) {
    QPixmap image(32, 32);
    image.fill(Qt::transparent);
    image.setDevicePixelRatio(2);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing);
    const QColor ink("#ccc");
    painter.setPen(QPen(ink, 1));
    painter.drawRoundedRect(QRectF(1.5, 1.5, 13, 13), 2, 2);
    painter.translate(8, 8);
    if (edge == Qt::RightEdge)
        painter.rotate(180);
    else if (edge == Qt::BottomEdge)
        painter.rotate(-90);
    painter.drawLine(QLineF(-2, -6, -2, 6));
    if (visible)
        painter.fillRect(QRectF(-6, -6, 4, 12), ink);
    return image;
}

class PanelButton final : public QToolButton {
public:
    PanelButton(QWidget *parent, Qt::Edge edge, const QString &name) : QToolButton(parent) {
        setCheckable(true);
        setFocusPolicy(Qt::TabFocus);
        setFixedSize(26, 24);
        setAccessibleName(name);
        setToolTip(name);
        setCursor(Qt::PointingHandCursor);
        QIcon symbol(panelGlyph(edge, false));
        symbol.addPixmap(panelGlyph(edge, true), QIcon::Normal, QIcon::On);
        setIcon(symbol);
        setIconSize({16, 16});
        setStyleSheet("QToolButton {padding:0;} QToolButton:focus {border:1px solid #0078d4;}");
    }

private:
    bool eventFilter(QObject *object, QEvent *event) override {
        if (event->type() == QEvent::Show || event->type() == QEvent::Hide) {
            // Un cambio por atajo o por cierre no debe ejecutar de nuevo el comando.
            const QSignalBlocker block(this);
            setChecked(event->type() == QEvent::Show);
        }
        return QToolButton::eventFilter(object, event);
    }
};

QMenuBar *menuBar(Window &window, QWidget *header) {
    if (QGuiApplication::platformName() == "cocoa") {
        auto *bar = new QMenuBar(&window);
        if (bar->isNativeMenuBar()) {
            // Cocoa selecciona la barra de la ventana activa.
            window.setMenuBar(bar);
            return bar;
        }
        delete bar;
    }
    auto *bar = new QMenuBar(header);
    bar->setNativeMenuBar(false);
    return bar;
}

void populate(QMenuBar *menus, Window &window) {
    auto action = [&window](QMenu *menu, const QString &label, const char *id,
                            QAction::MenuRole role = QAction::NoRole) {
        // Cocoa decide qué acciones fusionar al insertarlas en el menú.
        auto *item = new QAction(label, menu);
        item->setMenuRole(role);
        QObject::connect(item, &QAction::triggered, &window, [&window, id] { window.command(id); });
        menu->addAction(item);
    };
    auto *file = menus->addMenu("&File");
    action(file, "New Text File", "workbench.action.files.newUntitledFile");
    action(file, "Open File…", "workbench.action.files.openFile");
    action(file, "Open Folder…", "workbench.action.files.openFolder");
    action(file, "Save", "workbench.action.files.save");
    action(file, "Save As…", "workbench.action.files.saveAs");
    action(file, "Close Editor", "workbench.action.closeActiveEditor");
    action(file, "Close Window", "workbench.action.closeWindow");
    file->addSeparator();
    action(file, "Exit", "workbench.action.quit", QAction::QuitRole);
    auto *edit = menus->addMenu("&Edit");
    action(edit, "Undo", "undo");
    action(edit, "Redo", "redo");
    action(edit, "Find", "actions.find");
    action(edit, "Find in Files", "workbench.action.findInFiles");
    action(menus->addMenu("&Selection"), "Select All", "editor.action.selectAll");
    auto *view = menus->addMenu("&View");
    action(view, "Command Palette…", "workbench.action.showCommands");
    action(view, "Explorer", "workbench.view.explorer");
    action(view, "Extensions", "workbench.view.extensions");
    action(view, "Import Extension from Folder…", "vrs.importExtension");
    action(view, "Keyboard Shortcuts", "workbench.action.openGlobalKeybindings");
    action(view, "Primary Side Bar", "workbench.action.toggleSidebarVisibility");
    action(view, "Toggle Primary Side Bar Position", "workbench.action.toggleSidebarPosition");
    action(view, "Secondary Side Bar", "workbench.action.toggleAuxiliaryBar");
    action(view, "Panel", "workbench.action.togglePanel");
    action(view, "Split Editor", "workbench.action.splitEditor");
    auto *go = menus->addMenu("&Go");
    action(go, "Go to Definition", "editor.action.revealDefinition");
    action(go, "Trigger Suggest", "editor.action.triggerSuggest");
    action(go, "Toggle rust-analyzer (trusted projects only)", "vrs.toggleRustAnalyzer");
    action(go, "Go to File…", "workbench.action.quickOpen");
    action(go, "Go to Line…", "workbench.action.gotoLine");
    auto *editors = go->addMenu("Switch Editor");
    action(editors, "Next Editor", "workbench.action.nextEditor");
    action(editors, "Previous Editor", "workbench.action.previousEditor");
    action(editors, "Next Editor in Group", "workbench.action.nextEditorInGroup");
    action(editors, "Previous Editor in Group", "workbench.action.previousEditorInGroup");
    action(go, "First Editor Group", "workbench.action.focusFirstEditorGroup");
    action(go, "Second Editor Group", "workbench.action.focusSecondEditorGroup");
}

QToolButton *compactButton(QWidget *parent, QMenuBar *menus) {
    auto *compact = tool(parent, {}, QObject::tr("Menú principal"), 38);
    auto *popup = new QMenu(compact);
    popup->setMinimumWidth(242);
    popup->addActions(menus->actions());
    QPixmap lines(16, 16);
    lines.fill(Qt::transparent);
    {
        QPainter painter(&lines);
        painter.setPen(QColor("#ccc"));
        for (int y : {3, 7, 11})
            painter.drawLine(2, y, 13, y);
    }
    compact->setIcon(QIcon(lines));
    compact->setIconSize(lines.size());
    compact->setObjectName("compactMenu");
    compact->setMenu(popup);
    compact->setPopupMode(QToolButton::InstantPopup);
    compact->setFocusPolicy(Qt::StrongFocus);
    compact->setStyleSheet("QToolButton::menu-indicator {image:none;} "
                           "QToolButton:focus {border:1px solid #0078d4;}");
    compact->move(35, 6);
    return compact;
}
}

TitleBar::TitleBar(Window &window, Shell &shell)
    : QWidget(&shell), menus(menuBar(window, this)), compact(nullptr),
      quick(new QPushButton(this)), panels(new QWidget(this)) {
    setFixedHeight(Height);
    auto *brand = new QLabel(" V ", this);
    brand->setAlignment(Qt::AlignCenter);
    brand->setGeometry(0, 0, 36, Height);
    brand->setStyleSheet("color:#27a9ed;font-weight:bold;font-size:18px");

#ifdef Q_OS_LINUX
    auto uiFont = menus->font();
    uiFont.setFamilies({QStringLiteral("Noto Sans"), uiFont.family()});
    menus->setFont(uiFont);
    menus->setStyleSheet("QMenuBar::item {padding:9px 5px 5px 4px;}");
    quick->setFont(uiFont);
#endif
    populate(menus, window);
    if (!menus->isNativeMenuBar())
        compact = compactButton(this, menus);

    quick->setObjectName("commandCenter");
    quick->setAutoDefault(false);
    quick->setStyleSheet("QPushButton {color:#999;border:1px solid #3c3c3c;"
                         "border-radius:5px;padding-left:10px;text-align:left;font-size:13px;}"
                         "QPushButton:hover {background:#2a2a2a;color:#ccc;}"
                         "QPushButton:focus {border-color:#0078d4;}");
    setProject({});
    connect(quick, &QPushButton::clicked, &window, [&window] {
        window.command("workbench.action.quickOpen");
    });

    auto *row = arrange<QHBoxLayout>(panels);
    row->setContentsMargins(0, 1, 4, 0);
    side = new PanelButton(panels, Qt::LeftEdge, tr("Barra lateral principal"));
    bottom = new PanelButton(panels, Qt::BottomEdge, tr("Panel"));
    right = new PanelButton(panels, Qt::RightEdge, tr("Barra lateral secundaria"));
    side->setObjectName("togglePrimary");
    bottom->setObjectName("toggleBottom");
    right->setObjectName("toggleSecondary");
    for (auto *button : {side, bottom, right})
        row->addWidget(button);
    // Toggle de AT-SPI cambia la marca sin emitir clicked.
    connect(side, &QToolButton::toggled, &window, [&window] {
        window.command("workbench.action.toggleSidebarVisibility");
    });
    connect(bottom, &QToolButton::toggled, &shell, &Shell::togglePanel);
    connect(right, &QToolButton::toggled, &window, [&window] {
        window.command("workbench.action.toggleAuxiliaryBar");
    });
}

void TitleBar::swapSides(bool primaryRight) {
    const auto icon = side->icon();
    side->setIcon(right->icon());
    right->setIcon(icon);
    auto *row = static_cast<QHBoxLayout *>(panels->layout());
    row->setDirection(primaryRight ? QBoxLayout::RightToLeft : QBoxLayout::LeftToRight);
    auto *first = primaryRight ? right : side;
    auto *last = primaryRight ? side : right;
    setTabOrder(quick, first);
    setTabOrder(first, bottom);
    setTabOrder(bottom, last);
}

void TitleBar::observePanels(QWidget *primary, QWidget *panel, QWidget *secondary) {
    auto observe = [](QToolButton *button, QWidget *view) {
        view->installEventFilter(button);
        // Si se rechaza la operación, recuperar el estado de la vista.
        connect(button, &QToolButton::toggled, view, [button, view] {
            const QSignalBlocker block(button);
            button->setChecked(view->isVisible());
        });
    };
    observe(side, primary);
    observe(bottom, panel);
    observe(right, secondary);
}

void TitleBar::setProject(const QString &name) {
    const QString label = name.isEmpty() ? tr("Search") : name;
    quick->setText(QString(label).replace("&", "&&"));
    quick->setAccessibleName(name.isEmpty() ? tr("Buscar archivos") : tr("Buscar archivos en %1").arg(name));
    quick->setToolTip(quick->accessibleName());
}

void TitleBar::resizeEvent(QResizeEvent *event) {
    QWidget::resizeEvent(event);
    const int field = qRound(width() * 0.38);
    const int centered = (width() - field) / 2 + 26;
    int left = centered;
    // P01 en X11 deja espacio para las acciones y los controles del marco.
    // La referencia Wayland no incluye esos controles en la barra.
    constexpr int x11ActionsWidth = 289;
    if (QGuiApplication::platformName() == "xcb")
        left = std::min(left, width() - x11ActionsWidth - field);
    if (compact) {
        const auto menu = menus->sizeHint().boundedTo(size());
        const int menuEnd = menuStart + menu.width();
        const bool narrow = width() < 900 || centered < menuEnd;
        if (!narrow)
            left = std::max(left, menuEnd);
        menus->setGeometry(menuStart, (height() - menu.height()) / 2, menu.width(), menu.height());
        // Al ocultar el control enfocado Qt avanzaría al siguiente de la cadena.
        QWidget *shown = menus;
        QWidget *hidden = compact;
        if (narrow)
            std::swap(shown, hidden);
        shown->show();
        if (window()->focusWidget() == hidden)
            shown->setFocus(Qt::OtherFocusReason);
        hidden->hide();
    }
    const int panelStart = width() - panels->sizeHint().width();
    panels->setGeometry(panelStart, 0, width() - panelStart, height());
    const int start = std::max(76, left);
    quick->setGeometry(start, 6, std::clamp(panelStart - start, 0, field), 24);
}
