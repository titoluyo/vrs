#pragma once
#include <QWidget>
#include <QPointer>
#include "vrs-qt-bridge/src/lib.rs.h"

class Explorer;
class TitleBar;
class RecentEditors;
class QStackedWidget;
class Extensions;
class Window;
class QSplitter;
class GroupScroll;
class QSettings;
class QHBoxLayout;
class QLabel;
class QToolButton;
class QListWidget;

class Shell final : public QWidget {
public:
    Shell(Window &window, vrs::Session &session, QSettings *preferences);
    QSplitter *groups() const { return editors; }
    void toggleSide();
    bool primaryVisible() const;
    void focusSide();
    void closeSide();
    bool moveSide();
    void toggleSecondary();
    void showExplorer();
    void showExtensions();
    bool extensionControl(const QWidget *control) const;
    void syncExtensions(const QString &language, uint64_t version);
    void dockSearch(QWidget *widget, bool project);
    void focusActive(QWidget &editor);
    void togglePanel();
    void toggleMaximizedPanel();
    void restorePanel();
    void installProblems(QListWidget *list);
    void problems(bool hasProblems);
    void project(vrs::Tree tree);
    QString root() const;
    void showCurrent(vrs::Session &session, const QString &path);
    void cycle(const rust::Vec<vrs::Tab> &items);

private:
    void resizeEvent(QResizeEvent *) override;
    QWidget *activityBar(Window &window);
    QToolButton *activeButton() const;
    void syncActivity();
    void sideMargins();
    void fitColumns();
    void positionSide(bool toRight);
    QPointer<QSettings> preferences;
    QToolButton *filesButton;
    QToolButton *searchButton;
    QToolButton *extensionsButton;
    Explorer *explorer;
    QStackedWidget *sideViews;
    Extensions *extensions;
    QSplitter *columns;
    QSplitter *editors;
    GroupScroll *strip;
    QSplitter *center;
    QWidget *panel;
    QHBoxLayout *mainRow;
    QToolButton *maximize;
    QPointer<QWidget> priorFocus;
    int panelHeight = 258;
    QLabel *info;
    QListWidget *issues;
    QWidget *secondary;
    RecentEditors *recent;
    TitleBar *title;
    bool panelSized = false;
    int primaryWidth = 300;
    int secondaryWidth = 292;
    bool initialized = false;
};
