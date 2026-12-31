#include "keybinding_tools.h"
#include "shortcut_recorder.h"
#include <QHBoxLayout>
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QPainter>
#include <utility>

namespace {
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
