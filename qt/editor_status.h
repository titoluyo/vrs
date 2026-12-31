#pragma once
#include <QWidget>
#include "vrs-qt-bridge/src/lib.rs.h"

class QLabel;
class QToolButton;
class Window;

class EditorStatus final : public QWidget {
public:
    explicit EditorStatus(Window &window);
    void sync(const vrs::Pane &pane);

private:
    bool eventFilter(QObject *object, QEvent *event) override;
    Window &owner;
    QToolButton *position;
    QToolButton *indentation;
    QLabel *details;
    size_t token = 0;
};
