#include "keybinding_tools.h"
#include "shortcut_recorder.h"
#include "controls.h"
#include <QMouseEvent>
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QPainter>
#include <utility>

namespace {
QIcon headerIcon(bool close, bool expanded = false) {
    QPixmap pixmap(32, 32);
    pixmap.setDevicePixelRatio(2);
    pixmap.fill(Qt::transparent);
    QPainter p(&pixmap);
    p.setRenderHint(QPainter::Antialiasing);
    p.setPen(QColor("#ccc"));
    p.translate(8, 8);
    if (close) {
        p.drawLine(-5, -5, 5, 5);
        p.drawLine(-5, 5, 5, -5);
    } else {
        for (int i = 0; i < 4; ++i) {
            const qreal edge = expanded ? 2.5 : 5.5;
            const qreal tip = expanded ? 5.5 : 2.5;
            p.drawLine(QPointF(edge, edge), QPointF(edge, tip));
            p.drawLine(QPointF(edge, edge), QPointF(tip, edge));
            p.rotate(90);
        }
    }
    p.end();
    return QIcon(pixmap);
}

QIcon symbol(bool sorting) {
    QPixmap pixmap(32, 32);
    pixmap.setDevicePixelRatio(2);
    pixmap.fill(Qt::transparent);
    QPainter p(&pixmap);
    p.setPen(QColor("#ccc"));
    if (sorting) {
        p.drawLine(3, 1, 3, 14);
        p.drawLine(1, 12, 3, 14);
        p.drawLine(5, 12, 3, 14);
        p.drawRect(6, 2, 8, 5);
        p.drawRect(6, 9, 5, 4);
        p.drawLine(8, 4, 12, 4);
    } else {
        p.drawLine(1, 2, 6, 7);
        p.drawLine(1, 7, 6, 2);
        p.drawLine(8, 3, 14, 3);
        p.drawLine(8, 6, 14, 6);
        p.drawLine(3, 10, 14, 10);
        p.drawLine(3, 13, 14, 13);
    }
    p.end();
    return QIcon(pixmap);
}
}

KeybindingHeader::KeybindingHeader(QWidget *parent, const QPixmap &keyboard,
                                   std::function<void()> resizeTable, std::function<void()> closeTable)
    : QWidget(parent), expand(tool(this, {}, tr("Maximize Modal Editor"), 22)) {
    setObjectName("keybindingHeader");
    setFixedHeight(33);
    setStyleSheet("#keybindingHeader {background:#181818;border-bottom:1px solid #2b2b2b;}"
                  "#keybindingHeader QToolButton {padding:0;border-radius:4px;}"
                  "#keybindingHeader QToolButton:hover {background:#303030;}"
                  "#keybindingHeader QToolButton:checked {background:#37373d;}");
    auto *bar = arrange<QHBoxLayout>(this);
    bar->setContentsMargins(12, 0, 8, 0);
    auto *symbol = new QLabel(this);
    symbol->setPixmap(keyboard);
    bar->addWidget(symbol);
    bar->addSpacing(6);
    auto *title = headingLabel(this, "Keyboard Shortcuts");
#ifdef Q_OS_LINUX
    auto face = title->font();
    face.setFamilies({QStringLiteral("Noto Sans"), face.family()});
    title->setFont(face);
#endif
    bar->addWidget(title, 1);
    expand->setObjectName("maximizeKeybindings");
    expand->setCheckable(true);
    expand->setIcon(headerIcon(false));
    expand->setFixedHeight(22);
    bar->addWidget(expand);
    bar->addSpacing(4);
    auto *close = tool(this, {}, tr("Cerrar"), 22);
    close->setObjectName("closeKeybindings");
    close->setFixedHeight(22);
    close->setIcon(headerIcon(true));
    bar->addWidget(close);
    connect(close, &QToolButton::clicked, this, std::move(closeTable));
    connect(expand, &QToolButton::toggled, this, [this, resizeTable = std::move(resizeTable)](bool full) {
        expand->setIcon(headerIcon(false, full));
        expand->setAccessibleName(full ? tr("Restore Modal Editor") : tr("Maximize Modal Editor"));
        expand->setToolTip(expand->accessibleName());
        resizeTable();
    });
}

bool KeybindingHeader::expanded() const {
    return expand->isChecked();
}

void KeybindingHeader::mouseDoubleClickEvent(QMouseEvent *event) {
    if (event->button() == Qt::LeftButton) {
        expand->click();
        event->accept();
        return;
    }
    QWidget::mouseDoubleClickEvent(event);
}

KeybindingTools::KeybindingTools(QLineEdit *field, const QPixmap &icon, std::function<void()> refresh,
                                 std::function<void(bool)> sort)
    : QWidget(field->parentWidget()), query(field), badge(new QLabel(tr("Recording Keys"), this)),
      recorder(new ShortcutRecorder(this, field, icon, refresh)),
      order(new QToolButton(this)), clear(new QToolButton(this)) {
    hide();
    setObjectName("keybindingTools");
    setStyleSheet("#keybindingTools {background:#313131;}"
                  "QToolButton {background:transparent;border:none;border-radius:3px;}"
                  "QToolButton:hover {background:#484848;}"
                  "QToolButton:checked {background:#154e79;border:1px solid #0078d4;}");
    badge->setStyleSheet("background:#616161;color:white;font-size:10px;border-radius:3px;padding:4px;");
    order->setObjectName("sortByPrecedence");
    order->setAccessibleName(tr("Sort by Precedence (Highest first)"));
    order->setToolTip(order->accessibleName() + " (Alt+P)");
    order->setCheckable(true);
    order->setIcon(symbol(true));
    clear->setObjectName("clearKeybindingsFilter");
    clear->setAccessibleName(tr("Clear Keybindings Search"));
    clear->setToolTip(clear->accessibleName());
    clear->setIcon(symbol(false));
    clear->setEnabled(!query->text().isEmpty());
    auto *row = new QHBoxLayout(this);
    row->setContentsMargins(0, 0, 0, 0);
    row->setSpacing(4);
    row->addWidget(badge);
    for (auto *button : {static_cast<QToolButton *>(recorder), order, clear}) {
        button->setFocusPolicy(Qt::NoFocus);
        button->setFixedSize(22, 22);
        row->addWidget(button);
    }
    connect(recorder, &QToolButton::toggled, this, [this] { place(); });
    // AT-SPI invoca Toggle sin emitir clicked. Sincronizar ambos caminos.
    connect(order, &QToolButton::toggled, this, [this, sort = std::move(sort)](bool checked) {
        if (query->window()->focusWidget() == query)
            query->selectAll();
        sort(checked);
    });
    connect(field, &QLineEdit::textChanged, clear, [this](const QString &text) {
        clear->setEnabled(!text.isEmpty());
    });
    connect(clear, &QToolButton::clicked, this, [this, refresh = std::move(refresh)] {
        query->clear();
        refresh();
    });
    field->installEventFilter(this);
}

void KeybindingTools::enableForTable(bool active) {
    recorder->setChecked(false);
    setVisible(active);
    place();
}

void KeybindingTools::place() {
    badge->setVisible(recorder->isChecked() && query->width() >= badge->sizeHint().width() + 200);
    const int width = sizeHint().width();
    const auto rect = query->geometry();
    setGeometry(rect.right() - width - 13, rect.top() + (rect.height() - 22) / 2, width, 22);
    query->setTextMargins(0, 0, isHidden() ? 0 : width + 12, 0);
}

bool KeybindingTools::eventFilter(QObject *, QEvent *event) {
    if (event->type() == QEvent::FocusOut || event->type() == QEvent::Hide)
        recorder->setChecked(false);
    if (!isHidden() && (event->type() == QEvent::Move || event->type() == QEvent::Resize))
        place();
    return false;
}

bool KeybindingTools::handle(QKeyEvent *key) {
    if (recorder->handle(key))
        return true;
    if (key->key() != Qt::Key_P || key->modifiers() != Qt::AltModifier)
        return false;
    key->accept();
    if (key->type() == QEvent::KeyPress && !key->isAutoRepeat())
        order->click();
    return true;
}
