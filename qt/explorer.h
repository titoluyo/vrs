#pragma once
#include <QWidget>
#include "vrs-qt-bridge/src/lib.rs.h"

class Window;
class QModelIndex;
class QListView;
class QToolButton;
class Rows;

class Explorer final : public QWidget {
public:
    explicit Explorer(Window &window);
    void focusTree();
    void reset(vrs::Tree tree);
    void sync(vrs::Session &session);
    QString root() const;

private:
    bool eventFilter(QObject *object, QEvent *event) override;
    void activate(const QModelIndex &index, bool permanent);
    Window &owner;
    QWidget *space;
    Rows *rows;
    QListView *list;
    QToolButton *project;
};
