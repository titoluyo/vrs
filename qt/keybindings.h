#pragma once
#include "vrs-qt-bridge/src/lib.rs.h"
#include <QTreeWidget>
#include <functional>

class QListWidget;
QAbstractItemDelegate *commandRenderer(QListWidget *list, const std::function<void()> &inspect);
QString commandId(QListWidget *list);
void addIndentOption(QListWidget *list, const vrs::IndentOption &entry);
void addCommand(QListWidget *list, const vrs::Keybinding &entry);

class Keybindings final : public QTreeWidget {
public:
    explicit Keybindings(QWidget *parent);
    void replace(const rust::Vec<vrs::Keybinding> &rows, const QString &query);

private:
    void keyPressEvent(QKeyEvent *event) override;
    void resizeEvent(QResizeEvent *event) override;
};
