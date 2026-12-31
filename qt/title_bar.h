#pragma once
#include <QWidget>

class QMenuBar;
class QPushButton;
class QToolButton;
class Shell;
class Window;

class TitleBar final : public QWidget {
public:
    static constexpr int Height = 35;
    TitleBar(Window &window, Shell &shell);
    void observePanels(QWidget *primary, QWidget *panel, QWidget *secondary);
    void swapSides(bool primaryRight);
    void setProject(const QString &name);

private:
    void resizeEvent(QResizeEvent *event) override;
    QMenuBar *menus;
    QToolButton *compact;
    QPushButton *quick;
    QWidget *panels;
    QToolButton *side;
    QToolButton *bottom;
    QToolButton *right;
};
