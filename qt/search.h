#pragma once
#include <QFrame>
#include <QPointer>
#include "vrs-qt-bridge/src/lib.rs.h"

class Editor;
class Window;
class Shell;
class QLineEdit;
class QListWidget;
class QTimer;
class QLabel;
class QToolButton;

class SearchPanel final : public QFrame {
public:
    SearchPanel(Window &window, vrs::Session &session, Shell *parent);
    void start(bool inProject);
    void escape();
    void sync(Editor *editor, uint64_t revision);
private:
    bool eventFilter(QObject *, QEvent *) override;
    void hideEvent(QHideEvent *) override;
    void showEvent(QShowEvent *) override;
    void position();
    void schedule();
    void submit();
    void poll();
    void step(int delta);
    void resolveStep();
    void choose(int row);
    void dismiss();
    void error(const std::exception &exception);

    Window &owner;
    vrs::Session &model;
    Shell *shell;
    QPointer<Editor> active;
    QLabel *heading;
    QLineEdit *query;
    QToolButton *stop;
    QLabel *summary;
    QListWidget *rows;
    QTimer *delay;
    QTimer *updates;
    uint64_t generation = 0;
    uint64_t revision = 0;
    bool project = false;
    QPointer<QWidget> waitingFocus;
    int waiting = 0;
};
