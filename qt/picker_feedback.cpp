#include "picker_feedback.h"
#include <QAccessible>
#include <QCoreApplication>
#include <QKeySequence>
#include <QLineEdit>
#include <QListWidget>

PickerFeedback::PickerFeedback(QLineEdit *field) : query(field) {
    delay.setSingleShot(true);
    delay.setInterval(160);
    QObject::connect(&delay, &QTimer::timeout, query, [this] {
        if (!query->isVisible() || !query->hasFocus())
            return;
#if QT_VERSION >= QT_VERSION_CHECK(6, 8, 0)
        // Orca también lee los cambios de descripción. Usar un solo canal por fila.
        if (QAccessible::isActive()) {
            QAccessibleAnnouncementEvent event(query, message);
            QAccessible::updateAccessibility(&event);
        }
#else
        query->setAccessibleDescription(hint.isEmpty() ? message : message + ". " + hint);
#endif
    });
}

QString PickerFeedback::sideHint() {
    const auto shortcut = QKeySequence(Qt::CTRL | Qt::Key_Return).toString(QKeySequence::NativeText);
    return QCoreApplication::translate("PickerFeedback", "Open to the Side (%1)").arg(shortcut);
}

void PickerFeedback::clear() {
    delay.stop();
    message.clear();
    hint.clear();
    // Qt anuncia el placeholder anterior al volver a vaciar una descripción
    // ya vacía, incluso cuando la lista que lo usaba se acaba de ocultar.
    if (!query->accessibleDescription().isEmpty())
        query->setAccessibleDescription({});
}

void PickerFeedback::commands(const QListWidget &list) {
    const auto *item = list.currentItem();
    if (!item) {
        schedule(QCoreApplication::translate("PickerFeedback", "No matching commands"));
        return;
    }
    const auto section = item->data(Qt::AccessibleDescriptionRole).toString();
    auto next = QCoreApplication::translate("PickerFeedback", "%1 of %2, %3")
                    .arg(list.currentRow() + 1).arg(list.count()).arg(item->data(Qt::AccessibleTextRole).toString());
    if (!section.isEmpty())
        next.prepend(section + ". ");
    schedule(next);
}

void PickerFeedback::files(const QListWidget &list, bool pending, const QString &removed) {
    if (hint.isEmpty()) {
        hint = sideHint();
        query->setAccessibleDescription(hint);
    }
    const auto *item = list.currentItem();
    if (!item && removed.isEmpty() && (pending || (query->text().isEmpty() && !list.count()))) {
        delay.stop();
        message.clear();
        query->setAccessibleDescription(hint);
        return;
    }
    QString next;
    if (item) {
        next = QCoreApplication::translate("PickerFeedback", "%1 of %2, %3")
                   .arg(list.currentRow() + 1).arg(list.count()).arg(item->text());
    } else if (!removed.isEmpty()) {
        next = list.count() ? QCoreApplication::translate("PickerFeedback", "Choose a file with the arrow keys.")
                            : QCoreApplication::translate("PickerFeedback", "No recent files.");
    } else {
        next = list.count() ? QCoreApplication::translate("PickerFeedback", "Selection unavailable. Choose another file.")
                            : QCoreApplication::translate("PickerFeedback", "No matching files");
    }
    if (!removed.isEmpty())
        next = QCoreApplication::translate("PickerFeedback", "Removed %1 from Recently Opened. %2")
                   .arg(removed, next);
    schedule(next);
}

void PickerFeedback::schedule(const QString &next) {
    if (next == message)
        return;
    message = next;
    // Agrupar la escritura y los lotes del índice sin perder el último resultado.
    delay.start();
}
