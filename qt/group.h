#pragma once
#include "vertical_grid.h"
#include <QWidget>
#include <QSet>
#include <QHash>
#include "vrs-qt-bridge/src/lib.rs.h"

class Editor;
class Window;
class Tabs;
class QLabel;

// La división sobrevive al cambio de pestaña. Solo la vista visible compone texto.
class Group final : public QWidget {
public:
    Group(Window &owner, vrs::Session &session, size_t group);
    size_t id() const { return identity; }
    QString path() const { return currentPath; }
    Editor *editor() const { return current; }
    void retire(QWidget *container);
    void sync(const vrs::Pane &pane, bool reveal, bool tick);

private:
    void updateTabs();
    Window &window;
    vrs::Session &model;
    const size_t identity;
    QWidget *strip;
    Tabs *tabs;
    QLabel *crumb;
    Editor *current = nullptr;
    Editor *previous = nullptr;
    QString currentPath;
    QHash<qulonglong, EditorScroll> offsets;
};
