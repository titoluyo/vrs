#pragma once
#include <QWidget>
#include <functional>

class QLineEdit;
class QLabel;
class QToolButton;
class ShortcutRecorder;

// Controles propios de la búsqueda en la tabla de atajos.
class KeybindingTools final : public QWidget {
public:
    KeybindingTools(QLineEdit *query, const QPixmap &icon, std::function<void()> refresh,
                    std::function<void(bool)> sort);
    void enableForTable(bool active);
    bool handle(QKeyEvent *event);

private:
    bool eventFilter(QObject *, QEvent *) override;
    void place();
    QLineEdit *query;
    QLabel *badge;
    ShortcutRecorder *recorder;
    QToolButton *order;
    QToolButton *clear;
};
