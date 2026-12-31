#pragma once
#include "vertical_grid.h"
#include "picker_feedback.h"
#include <QFrame>
#include <QPointer>
#include "vrs-qt-bridge/src/lib.rs.h"

class QLineEdit;
class QAbstractItemDelegate;
class FileRows;
class QListWidget;
class QTimer;
class Keybindings;
class KeybindingTools;
class KeybindingHeader;
class QHBoxLayout;
class Editor;
class Window;
class Shell;

class Picker final : public QFrame {
public:
    Picker(Window &window, vrs::Session &session, const Shell &shell);
    void start(vrs::Task task, QWidget *origin, const QString &preset = {});
    void dismiss();
private:
    bool eventFilter(QObject *, QEvent *) override;
    void updateResults(bool changed, const QString &removed = {});
    void switchMode(vrs::Task task);
    void restorePreview();
    void hideResults();
    void updateLine(bool confirm);
    void place();
    void accept(bool beside = false);
    void inspectShortcut();
    void forgetRecent(int row);
    void cancel();
    Window &owner;
    const Shell &shell;
    vrs::Session &model;
    QLineEdit *query;
    PickerFeedback feedback;
    QListWidget *list;
    FileRows *files;
    QAbstractItemDelegate *commands;
    QTimer *poll;
    QFrame *shade;
    KeybindingHeader *header;
    QHBoxLayout *field;
    QWidget *table;
    Keybindings *bindings;
    KeybindingTools *tools;
    vrs::Task mode = vrs::Task::Ignored;
    uint64_t generation = 0;
    QPointer<Editor> source;
    QPointer<QWidget> returnFocus;
    EditorScroll originalScroll;
    bool navigated = false;
    bool cyclingFiles = false;
    bool confirmPending = false;
};
