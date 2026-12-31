#pragma once
#include <QToolButton>
#include <functional>

class QLineEdit;

// Solo captura gestos del filtro. La tabla y el resolvedor siguen en Rust.
class ShortcutRecorder final : public QToolButton {
public:
    ShortcutRecorder(QWidget *parent, QLineEdit *field, const QPixmap &icon, std::function<void()> refresh);
    bool handle(QKeyEvent *event);

private:
    QLineEdit *query;
    std::function<void()> refresh;
    QString first;
};
