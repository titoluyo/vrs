#pragma once
#include <QWidget>
#include <functional>

class QLineEdit;
class QLabel;
class QToolButton;
class ShortcutRecorder;

class KeybindingHeader final : public QWidget {
public:
    KeybindingHeader(QWidget *parent, const QPixmap &keyboard,
                     std::function<void()> resizeTable, std::function<void()> closeTable);
    bool expanded() const;

private:
    void mouseDoubleClickEvent(QMouseEvent *event) override;
    QToolButton *expand;
};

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
