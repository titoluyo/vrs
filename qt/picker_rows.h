#pragma once
#include <QStyledItemDelegate>
#include <functional>

class QListWidget;
class QListWidgetItem;
class QToolButton;

// Cada acción reutiliza un botón para la selección y otro para el puntero.
class PickerRows : public QStyledItemDelegate {
protected:
    PickerRows(QListWidget *view, QToolButton *current, QToolButton *underMouse,
               const QString &name, const QString &hint, const std::function<void()> &activate);
    void addTrailingAction(const QString &name, const QString &hint,
                           const std::function<void(int)> &activate);
    void refreshButtons();
    bool pointed(const QModelIndex &index) const;
    void cancelPress();
    QListWidget *list;
    bool trailingVisible = false;

private:
    struct Buttons {
        QToolButton *selected = nullptr;
        QToolButton *hovered = nullptr;
        QString accessible;
    };
    void setup(const Buttons &buttons, const QString &hint, const std::function<void(int)> &activate);
    bool eventFilter(QObject *object, QEvent *event) override;
    void place(bool current, QListWidgetItem *item);
    void position(QToolButton *button, QListWidgetItem *item, const QString &name, int offset);
    Buttons primary;
    Buttons trailing;
};
