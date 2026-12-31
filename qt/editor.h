#pragma once
#include "vertical_grid.h"
#include <QAbstractScrollArea>
#include "line_layout.h"
#include <map>
#include <memory>
#include <optional>
#include "vrs-qt-bridge/src/lib.rs.h"

class Window;
class QTimer;

// La identidad pertenece al registro. Solo la geometría y las líneas
// visibles pertenecen a este widget.
class Editor final : public QAbstractScrollArea {
public:
    static void installAccessibility();
    Editor(Window &window, vrs::Session &session, size_t token);
    void sync(const vrs::Pane &pane, bool reveal, bool tick);
    void retire();
    void resume();
    EditorScroll scrollPosition() const;
    void restoreScroll(EditorScroll offset);
    void previewLine(vrs::Point target);
    void clearLinePreview();
    size_t token() const { return id; }
    bool activeView() const { return active; }
    bool composing() const { return !preedit.isEmpty(); }
    int pageSize() const;
    QVariant inputMethodQuery(Qt::InputMethodQuery query) const override;
    vrs::Point cursor() const { return head; }

private:
    friend class AccessibleEditor;
    void inputMethodEvent(QInputMethodEvent *) override;
    void clearPreedit();
    void revealPreedit();
    void updateInputContext(bool replaced = false);
    void publishInputFocus(QObject *object);
    const vrs::InputContext &inputContext() const;
    int preeditStart() const;
    LineLayout &preview(LineLayout &source);
    void drawPreedit(QPainter &painter, QPointF origin, LineLayout &source);
    static constexpr int cursorWidth = 2;
    static constexpr int preeditWidth = 1;
    static constexpr int textTop = 2;
    QRect textRect(vrs::Point point, QTextLine::CursorPosition mode);
    vrs::Point hit(QPoint position, QTextLine::CursorPosition mode = QTextLine::CursorBetweenCharacters);
    void refreshMetrics();
    void notifyAccessibility(uint64_t previous, bool moved);
    bool event(QEvent *) override;
    void resizeEvent(QResizeEvent *) override;
    void scrollContentsBy(int, int) override;
    void paintEvent(QPaintEvent *) override;
    void mousePressEvent(QMouseEvent *) override;
    void mouseDoubleClickEvent(QMouseEvent *) override;
    void mouseMoveEvent(QMouseEvent *) override;
    void mouseReleaseEvent(QMouseEvent *) override;
    bool viewportEvent(QEvent *) override;
    bool onLineNumber(QPoint pixel) const;
    void startSpan(QMouseEvent *event, vrs::Point origin, vrs::Point point, vrs::PointerSpan span);
    void stopDrag();
    void cancelMouseSelection();
    void extendDrag();
    void scrollDrag();
    QTimer *dragTimer;
    std::optional<QPoint> dragPoint;
    struct MouseSelection {
        vrs::Point origin;
        QPoint pixel;
        quint64 timestamp;
        vrs::PointerSpan span;
    };
    std::optional<MouseSelection> mouseSelection;
    // Mayús puede invertir el arrastre aun después de soltar y copiar.
    std::optional<vrs::Point> lineAnchor;
    int step() const;
    EditorScroll viewportScroll() const;
    int rowTop(int row) const;
    int tabWidth() const;
    int gutter() const;
    void updateRange(bool keepLeft = false);
    void measureWidths();
    void prepare();
    void loadRows(int first, int end);
    void showCursor();
    void revealText(vrs::Point start, vrs::Point end);

    Window &owner;
    vrs::Session &model;
    const size_t id;
    vrs::Point head{}, anchor{};
    QTimer *widthTimer;
    QTimer *primaryTimer = nullptr;
    bool synchronizedOnce = false;
    bool active = false;
    bool retired = false;
    bool blank = false;
    mutable std::optional<vrs::InputContext> context;
    QString preedit;
    int preeditCursor = 0;
    std::optional<EditorScroll> preeditOrigin;
    bool showPreeditCursor = true;
    bool applyingIme = false;
    mutable QRect imeCursor;
    uint64_t revision = 0;
    vrs::Colors colors{};
    bool rustSource = false;
    bool retrySyntax = false;
    bool verifyText = false;
    int previewRow = -1;
    int tabColumns = 0;
    int rows = 1;
    VerticalGrid grid{1, 19};
    int maxWidth = 0;
    SegmentCache cache{64 * 1024};
    std::map<int, std::unique_ptr<LineLayout>> layouts;
    // Fuera del mapa para impedir consultas al texto de la revisión anterior.
    decltype(layouts)::node_type editedRow;
    std::unique_ptr<LineLayout> preeditLine;
};
