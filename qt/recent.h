#pragma once
#include <QListWidget>
#include <QTimer>
#include "vrs-qt-bridge/src/lib.rs.h"

class Window;
class TabClose;

class RecentEditors final : public QListWidget {
public:
    RecentEditors(Window &window, QWidget *parent);
    void sync(const rust::Vec<vrs::Tab> &items);

private:
    void scrollContentsBy(int dx, int dy) override;
    void leaveEvent(QEvent *event) override;
    struct CloseButton {
        const char *name;
        TabClose *widget = nullptr;
        size_t token = 0;
    };
    void place(CloseButton &control, QListWidgetItem *item);
    void retire(TabClose *button);
    void updateButtons();
    void announce();
    QTimer feedback;
    QTimer cleanup;
    QList<TabClose *> retired;
    Window &owner;
    CloseButton selected{"closeRecent"};
    CloseButton hovered{"closeHovered"};
};
