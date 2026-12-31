#pragma once
#include <QObject>
#include "vrs-qt-bridge/src/lib.rs.h"

class Window;
class Shell;
class QListWidget;
class QLabel;
class QTimer;

// Solo se sondea mientras hay un proceso solicitado por el usuario.
class LanguageTools final : public QObject {
public:
    LanguageTools(Window &owner, vrs::Session &session, Shell &shell);
    void poll();
private:
    bool eventFilter(QObject *, QEvent *) override;
    void choose(int row);
    void problem(int row);
    void suggestions(const vrs::LanguageUpdate &update);
    void clear();
    Window &window;
    vrs::Session &model;
    Shell &shell;
    QTimer *timer;
    QLabel *indicator;
    QListWidget *issues;
    QListWidget *menu;
    uint64_t generation = 0;
    uint64_t serial = 0;
};
