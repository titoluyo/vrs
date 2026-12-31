#include "editor.h"
#include "controls.h"
#include "window.h"
#include <QAccessibleWidget>
#include <QTextBoundaryFinder>
#include <algorithm>
#include <limits>

namespace {
int boundedOffset(size_t offset) {
    return int(std::min(offset, size_t(std::numeric_limits<int>::max())));
}

// Un extremo negativo indica que falta contexto en esa dirección.
// Qt agrupa los separadores entre palabras, incluso si contienen LF.
struct WordSpan { int start, end; };

WordSpan wordSpan(const QString &value, int at, vrs::LineQuery query) {
    QTextBoundaryFinder finder(QTextBoundaryFinder::Word, value);
    finder.setPosition(at);
    const auto edge = [&finder] {
        return finder.boundaryReasons() & (QTextBoundaryFinder::StartOfItem | QTextBoundaryFinder::EndOfItem);
    };
    const auto step = [&finder, &edge](bool forward) {
        while ((forward ? finder.toNextBoundary() : finder.toPreviousBoundary()) >= 0)
            if (edge())
                return int(finder.position());
        return -1;
    };
    if (query == vrs::LineQuery::Following)
        return {step(true), step(true)};
    const int left = edge() ? at : step(false);
    if (query == vrs::LineQuery::Previous)
        return {step(false), left};
    finder.setPosition(at);
    return {left, step(true)};
}

// Una vista que Rust ya cerró puede seguir en Qt durante el cambio de grupo.
// Devolver un valor vacío si su identificador ya no se puede resolver.
template<typename T, typename Read>
T queryOr(T fallback, Read read) {
    try {
        return read();
    } catch (const std::exception &) {
        return fallback;
    }
}
}

class AccessibleEditor final : public QAccessibleWidget,
                               public QAccessibleTextInterface,
                               public QAccessibleEditableTextInterface {
public:
    explicit AccessibleEditor(Editor *view) : QAccessibleWidget(view, QAccessible::EditableText) {}
    void *interface_cast(QAccessible::InterfaceType type) override {
        if (view()->retired)
            return nullptr;
        if (type == QAccessible::TextInterface)
            return static_cast<QAccessibleTextInterface *>(this);
        if (type == QAccessible::EditableTextInterface)
            return static_cast<QAccessibleEditableTextInterface *>(this);
        return QAccessibleWidget::interface_cast(type);
    }

    QAccessible::State state() const override {
        auto state = QAccessibleWidget::state();
        if (view()->retired)
            return state;
        state.editable = true;
        state.multiLine = true;
        state.selectableText = true;
        return state;
    }

    QString text(QAccessible::Text role) const override {
        if (role == QAccessible::Name)
            return view()->accessibleName();
        return QAccessibleWidget::text(role);
    }

    int selectionCount() const override {
        auto s = offsets();
        return int(s.head != s.anchor);
    }
    void selection(int index, int *start, int *end) const override {
        auto s = offsets();
        if (index != 0 || s.head == s.anchor) {
            *start = *end = -1;
            return;
        }
        *start = boundedOffset(std::min(s.head, s.anchor));
        *end = boundedOffset(std::max(s.head, s.anchor));
    }
    void addSelection(int start, int end) override { setSelection(0, start, end); }
    void setSelection(int index, int start, int end) override {
        if (index == 0 && !view()->retired)
            view()->owner.apply(view()->id, start, end, false);
    }
    void removeSelection(int index) override {
        if (index == 0)
            setCursorPosition(cursorPosition());
    }
    int cursorPosition() const override { return boundedOffset(offsets().head); }
    void setCursorPosition(int pos) override { setSelection(0, pos, pos); }
    void deleteText(int start, int end) override { replaceText(start, end, {}); }
    void insertText(int at, const QString &text) override { replaceText(at, at, text); }
    void replaceText(int start, int end, const QString &text) override {
        if (!view()->retired)
            view()->owner.apply(view()->id, start, end, true, text);
    }
    int characterCount() const override {
        if (view()->retired)
            return 0;
        return queryOr(0, [this] { return boundedOffset(view()->model.length(view()->id)); });
    }
    QString text(int start, int end) const override {
        if (end == -1)
            end = characterCount();
        if (view()->retired || start < 0 || end < start)
            return {};
        return queryOr(QString(), [this, start, end] {
            return labelOf(view()->model.range(view()->id, size_t(start), size_t(end)));
        });
    }
    QString textAtOffset(int at, QAccessible::TextBoundaryType boundary,
                         int *start, int *end) const override {
        // Qt consulta el documento completo para calcular estos límites.
        if (boundary == QAccessible::WordBoundary)
            return readWord(at, vrs::LineQuery::Current, start, end);
        if (boundary == QAccessible::CharBoundary || boundary == QAccessible::SentenceBoundary)
            return readUnit(at, boundary, vrs::LineQuery::Current, start, end);
        if (boundary == QAccessible::LineBoundary && at >= -1)
            return readLine(at, vrs::LineQuery::Current, start, end, characterCount());
        return QAccessibleTextInterface::textAtOffset(at, boundary, start, end);
    }
    QString textBeforeOffset(int at, QAccessible::TextBoundaryType boundary,
                             int *start, int *end) const override {
        if (boundary == QAccessible::WordBoundary)
            return readWord(at, vrs::LineQuery::Previous, start, end);
        if (boundary == QAccessible::CharBoundary || boundary == QAccessible::SentenceBoundary)
            return readUnit(at, boundary, vrs::LineQuery::Previous, start, end);
        if (boundary == QAccessible::LineBoundary && at >= -1)
            return readLine(at, vrs::LineQuery::Previous, start, end, characterCount());
        return QAccessibleTextInterface::textBeforeOffset(at, boundary, start, end);
    }
    QString textAfterOffset(int at, QAccessible::TextBoundaryType boundary,
                            int *start, int *end) const override {
        if (boundary == QAccessible::WordBoundary)
            return readWord(at, vrs::LineQuery::Following, start, end);
        if (boundary == QAccessible::CharBoundary || boundary == QAccessible::SentenceBoundary)
            return readUnit(at, boundary, vrs::LineQuery::Following, start, end);
        if (boundary == QAccessible::LineBoundary && at >= -1)
            return readLine(at, vrs::LineQuery::Following, start, end, characterCount());
        return QAccessibleTextInterface::textAfterOffset(at, boundary, start, end);
    }
    QRect characterRect(int at) const override {
        if (view()->retired || at < 0)
            return {};
        return queryOr(QRect(), [this, at] {
            const auto point = view()->model.location(view()->id, size_t(at));
            auto box = view()->textRect(point, QTextLine::CursorOnCharacter);
            if (!box.isEmpty())
                box.moveTopLeft(view()->mapToGlobal(box.topLeft()));
            return box;
        });
    }
    int offsetAtPoint(const QPoint &point) const override {
        auto *editor = view();
        const auto pos = editor->viewport()->mapFromGlobal(point);
        if (editor->retired || !editor->viewport()->rect().contains(pos))
            return -1;
        return queryOr(-1, [editor, pos] {
            return boundedOffset(editor->model.offset(editor->id, editor->hit(pos, QTextLine::CursorOnCharacter)));
        });
    }
    void scrollToSubstring(int start, int end) override {
        if (view()->retired || start < 0 || end < start)
            return;
        auto *editor = view();
        try {
            const auto from = editor->model.location(editor->id, size_t(start));
            const auto to = editor->model.location(editor->id, size_t(end));
            editor->revealText(from, to);
        } catch (const std::exception &) {
            // Los extremos pueden pertenecer a una revisión o vista que ya no existe.
            return;
        }
    }
    QString attributes(int, int *start, int *end) const override {
        *start = 0;
        *end = characterCount();
        return {};
    }
private:
    Editor *view() const { return static_cast<Editor *>(widget()); }
    QString readLine(int at, vrs::LineQuery query, int *start, int *end, int count) const {
        *start = *end = -1;
        if (!count || at > count)
            return {};
        return queryOr(QString(), [this, at, count, query, start, end] {
            const auto line = view()->model.text_line(view()->id, size_t(at == -1 ? count : at), query);
            if (!line.found)
                return QString();
            const auto value = labelOf(line.text);
            if (line.start > size_t(count) || value.size() > count - int(line.start))
                return QString();
            *start = int(line.start);
            *end = *start + int(value.size());
            return value;
        });
    }
    QString readWord(int at, vrs::LineQuery query, int *start, int *end) const {
        *start = *end = -1;
        const int count = characterCount();
        if (at == -1)
            at = count;
        if (!count || at < 0 || at > count || (at == 0 && query == vrs::LineQuery::Previous))
            return {};

        int base, limit;
        auto value = readLine(std::min(at, count - 1), vrs::LineQuery::Current, &base, &limit, count);
        while (base >= 0 && base <= at && at <= limit && !value.isEmpty()) {
            const auto span = wordSpan(value, at - base, query);
            // Ampliar por líneas completas. Duplicar el alcance evita recorrer
            // miles de líneas en blanco con una llamada a Rust por línea.
            const int width = limit - base;
            int ignored;
            if (query != vrs::LineQuery::Following && span.start < 0 && base > 0) {
                const int old = base;
                readLine(std::max(0, base - width), vrs::LineQuery::Current, &base, &ignored, count);
                if (base < 0 || base >= old)
                    return {};
            } else if (query != vrs::LineQuery::Previous && span.end < 0 && limit < count) {
                const int old = limit;
                readLine(limit + std::min(width - 1, count - 1 - limit),
                         vrs::LineQuery::Current, &ignored, &limit, count);
                if (limit <= old)
                    return {};
            } else {
                if (query == vrs::LineQuery::Following && span.start < 0)
                    return {};
                if (query == vrs::LineQuery::Previous && span.end <= 0) {
                    *end = 0;
                    return {};
                }
                const int left = std::max(0, span.start);
                const int right = span.end < 0 ? width : span.end;
                if (left >= right)
                    return {};
                *start = base + left;
                *end = base + right;
                return value.mid(left, right - left);
            }
            value = text(base, limit);
        }
        return {};
    }
    QString readUnit(int at, QAccessible::TextBoundaryType boundary, vrs::LineQuery query,
                     int *start, int *end) const {
        *start = *end = -1;
        const int count = characterCount();
        if (at == -1)
            at = count;
        if (!count || at < 0 || at > count || (at == 0 && query == vrs::LineQuery::Previous))
            return {};
        // El último LF puede dejar una línea vacía. La unidad anterior al
        // final siempre contiene la última unidad UTF-16 del documento.
        if (at == count) {
            if (query != vrs::LineQuery::Previous)
                return {};
            --at;
            query = vrs::LineQuery::Current;
        }

        // El LF termina grafemas y oraciones. Se puede segmentar su
        // línea de forma independiente, también si at parte un sustituto.
        int base, limit;
        const auto line = readLine(at, vrs::LineQuery::Current, &base, &limit, count);
        if (base < 0 || at < base || at > limit)
            return {};
        const auto type = boundary == QAccessible::CharBoundary
            ? QTextBoundaryFinder::Grapheme : QTextBoundaryFinder::Sentence;
        QTextBoundaryFinder finder(type, line);
        finder.setPosition(at - base);
        if (!finder.isAtBoundary())
            finder.toPreviousBoundary();
        int left = int(finder.position());
        if (query == vrs::LineQuery::Previous) {
            if (!left) {
                // Qt conserva el extremo 0 al preguntar desde el interior
                // de la primera unidad del documento.
                if (!base) {
                    *end = 0;
                    return {};
                }
                return readUnit(base - 1, boundary, vrs::LineQuery::Current, start, end);
            }
            left = int(finder.toPreviousBoundary());
        } else if (query == vrs::LineQuery::Following) {
            left = int(finder.toNextBoundary());
            if (left == line.size())
                return readUnit(limit, boundary, vrs::LineQuery::Current, start, end);
        }
        const int right = int(finder.toNextBoundary());
        if (left < 0 || right <= left)
            return {};
        *start = base + left;
        *end = base + right;
        return line.mid(left, right - left);
    }
    vrs::Offsets offsets() const {
        if (view()->retired)
            return {};
        return queryOr(vrs::Offsets{}, [this] { return view()->model.offsets(view()->id); });
    }
};

void Editor::installAccessibility() {
    static const bool registered = [] {
        QAccessible::installFactory([](const QString &, QObject *object) -> QAccessibleInterface * {
            if (auto *editor = dynamic_cast<Editor *>(object))
                return new AccessibleEditor(editor);
            return nullptr;
        });
        return true;
    }();
    Q_UNUSED(registered);
}

void Editor::notifyAccessibility(uint64_t previous, bool moved) {
    if (!QAccessible::isActive() || (previous == revision && !moved))
        return;
    const auto offsets = model.offsets(id);
    int cursor = boundedOffset(offsets.head);
    int other = boundedOffset(offsets.anchor);
    if (previous != revision) {
        const auto edit = model.text_change(id, previous);
        const int at = boundedOffset(edit.start);
        const auto removed = labelOf(edit.removed);
        const auto inserted = labelOf(edit.inserted);
        const auto fits = std::numeric_limits<int>::max() - at;
        if ((removed.isEmpty() && inserted.isEmpty()) || size_t(at) != edit.start
            || removed.size() > fits || inserted.size() > fits) {
            QAccessibleEvent event(this, QAccessible::DocumentContentChanged);
            QAccessible::updateAccessibility(&event);
        } else if (removed.isEmpty()) {
            QAccessibleTextInsertEvent event(this, at, inserted);
            event.setCursorPosition(cursor);
            QAccessible::updateAccessibility(&event);
        } else if (inserted.isEmpty()) {
            QAccessibleTextRemoveEvent event(this, at, removed);
            event.setCursorPosition(cursor);
            QAccessible::updateAccessibility(&event);
        } else {
            QAccessibleTextUpdateEvent event(this, at, removed, inserted);
            event.setCursorPosition(cursor);
            QAccessible::updateAccessibility(&event);
        }
    }
    QAccessibleTextSelectionEvent selection(this, std::min(cursor, other), std::max(cursor, other));
    selection.setCursorPosition(cursor);
    QAccessible::updateAccessibility(&selection);
    QAccessibleTextCursorEvent caret(this, cursor);
    QAccessible::updateAccessibility(&caret);
}
