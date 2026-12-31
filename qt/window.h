#pragma once
#include <QMainWindow>
#include <exception>
#include <optional>
#include "vrs-qt-bridge/src/lib.rs.h"

class Editor;
class Group;
class LanguageTools;
class Picker;
class SearchPanel;
class Shell;
class QTimer;
class QMessageBox;
class QSettings;
class EditorStatus;

class Window final : public QMainWindow {
public:
    explicit Window(QSettings *preferences = nullptr);
    ~Window() override;
    bool openFile(const QString &path);
    bool importExtension(const QString &path);
    bool openProject(const QString &path);
    vrs::Progress progress() const;
    bool press(Editor &editor, const QKeyEvent &event);
    void beginComposition();
    void commit(size_t token, const QString &text);
    void apply(size_t token, int start, int end, bool replace, const QString &text = {});
    void pastePrimary(Editor &editor, vrs::Point point);
    void publishPrimary(size_t token);
    bool selectAt(size_t token, vrs::Point position, bool extend);
    bool selectSpan(size_t token, vrs::Point anchor, vrs::Point head, vrs::PointerSpan span);
    void explore(uint64_t generation, size_t row, bool permanent);
    void reload();
    void tab(size_t token, vrs::TabAction action);
    void chooseIndentation(size_t token);
    void setIndentation(size_t token, bool spaces, size_t width);
    void command(const char *id);
    Editor *editorAt(int index) const;
    int groupCount() const;

private:
    friend class Picker;
    friend class SearchPanel;
    friend class Extensions;
    friend class LanguageTools;
    bool event(QEvent *) override;
    bool eventFilter(QObject *, QEvent *) override;
    void closeEvent(QCloseEvent *) override;
    void dragEnterEvent(QDragEnterEvent *) override;
    void dropEvent(QDropEvent *) override;
    Editor *dropTarget(const QDropEvent &event) const;
    void refresh(bool reveal, bool tick = false, std::optional<size_t> splitFrom = {});
    void perform(vrs::Directive directive);
    vrs::Choice confirmSave(const QString &target);
    bool resolveDialogs(vrs::Directive directive);
    void report(const std::exception &error);
    Group *groupAt(int index) const;

    rust::Box<vrs::Session> session;
    Shell *shell;
    Picker *picker;
    SearchPanel *search;
    LanguageTools *language;
    QWidget *retired;
    Group *lastClosed = nullptr;
    QMessageBox *lastPrompt = nullptr;
    QTimer *timer;
    EditorStatus *status;
};
