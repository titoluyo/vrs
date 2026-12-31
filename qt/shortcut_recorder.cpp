#include "shortcut_recorder.h"
#include "shortcut_key.h"
#include <QKeyEvent>
#include <QLineEdit>
#include <utility>

namespace {
QString stroke(const QKeyEvent &key) {
    if (key.key() == Qt::Key_unknown || key.key() == Qt::Key_Control || key.key() == Qt::Key_Shift
        || key.key() == Qt::Key_Meta || key.key() == Qt::Key_Alt || key.key() == Qt::Key_AltGr)
        return {};
    auto code = shortcutKey(key);
    if (code == Qt::Key_Backtab)
        code = Qt::Key_Tab;
    if (code == Qt::Key_Return)
        code = Qt::Key_Enter;
    auto name = QKeySequence(code).toString(QKeySequence::PortableText).toLower();
    if (code == Qt::Key_PageDown)
        name = "pagedown";
    if (code == Qt::Key_PageUp)
        name = "pageup";
    if (name.isEmpty())
        return {};
    auto mods = key.modifiers();
    QString result;
#ifdef Q_OS_MACOS
    // Qt intercambia Control y Meta al representar las teclas de Apple.
    if (mods.testFlag(Qt::MetaModifier))
        result += "ctrl+";
    if (mods.testFlag(Qt::ControlModifier))
        result += "cmd+";
#else
    if (mods.testFlag(Qt::ControlModifier))
        result += "ctrl+";
    if (mods.testFlag(Qt::MetaModifier))
        result += "meta+";
#endif
    if (mods.testFlag(Qt::AltModifier))
        result += "alt+";
    if (mods.testFlag(Qt::ShiftModifier) || key.key() == Qt::Key_Backtab)
        result += "shift+";
    return result + name;
}
}

ShortcutRecorder::ShortcutRecorder(QWidget *parent, QLineEdit *field, const QPixmap &icon, std::function<void()> refresh)
    : QToolButton(parent), query(field), refresh(std::move(refresh)) {
    setObjectName("recordKeys");
    setAccessibleName(tr("Record Keys"));
    setToolTip(tr("Record Keys (Alt+K)"));
    setIcon(icon);
    setIconSize(QSize(14, 10));
    setCheckable(true);
    connect(field, &QLineEdit::textChanged, this, [this](const QString &text) {
        if (text.isEmpty())
            first.clear();
    });
    connect(this, &QToolButton::toggled, this, [this](bool active) {
        first.clear();
        query->setReadOnly(active);
        query->setPlaceholderText(active ? tr("Recording Keys. Press Escape to exit")
                                         : tr("Type to search in keybindings"));
        query->setAccessibleDescription(active ? query->placeholderText() : QString());
    });
    connect(this, &QToolButton::clicked, this, [this] {
        query->setFocus();
        query->selectAll();
    });
}

bool ShortcutRecorder::handle(QKeyEvent *key) {
    const bool start = key->key() == Qt::Key_K && key->modifiers() == Qt::AltModifier;
    if (!isChecked() && !start)
        return false;
    key->accept();
    if (key->type() == QEvent::ShortcutOverride || key->isAutoRepeat())
        return true;
    if (!isChecked()) {
        click();
        return true;
    }
    if (key->key() == Qt::Key_Escape)
        return false; // El selector restaura el foco del editor.
    const auto next = stroke(*key);
    if (next.isEmpty())
        return true;
    const auto sequence = first.isEmpty() ? next : first + " " + next;
    first = first.isEmpty() ? next : QString();
    query->setText("\"" + sequence + "\"");
    refresh();
    return true;
}
