#include "window.h"
#include "shortcut_key.h"
#include "input_focus.h"
#include "shell.h"
#include "editor.h"
#include <QKeyEvent>
#include "controls.h"
#include <QClipboard>
#include <QMimeData>
#include <QPointer>
#include <QGuiApplication>
#include <QKeySequence>
#include <stdexcept>
#ifdef Q_OS_WIN
#include <windows.h>
#endif

namespace {
const auto clipFormat = QStringLiteral("application/x-vrs-line");

// La transferencia puede procesar eventos de Qt. Vigilar el foco original
// incluso si vuelve antes de recibir el texto. Un clic central puede apuntar
// a otro grupo, por lo que el editor de destino y el foco son independientes.
class ClipboardTransfer final : public QObject {
public:
    explicit ClipboardTransfer(Editor &editor)
        : view(&editor), origin(editor.window()->focusWidget()) {
        editor.window()->installEventFilter(this);
        if (origin)
            origin->installEventFilter(this);
    }

    bool current() const {
        return !interrupted && view && view->isVisible() && !view->composing()
            && view->window()->focusWidget() == origin;
    }

private:
    bool eventFilter(QObject *, QEvent *event) override {
        if (event->type() == QEvent::FocusOut || event->type() == QEvent::WindowDeactivate)
            interrupted = true;
        return false;
    }

    QPointer<Editor> view;
    QPointer<QWidget> origin;
    bool interrupted = false;
};

vrs::ClipMode clipMode(const QMimeData &mime) {
    const auto marker = mime.data(clipFormat);
    if (marker == "1")
        return vrs::ClipMode::Line;
    if (marker == "0")
        return vrs::ClipMode::Selection;
    return vrs::ClipMode::Unknown;
}

#ifdef Q_OS_WIN
// Qt puede completar Ctrl+Alt con el carácter de la tecla sin modificadores
// cuando Windows no emitió WM_CHAR. Consultar la distribución activa sin
// cambiar el estado de teclas muertas (bit 2 desde Windows 10 1607).
bool layoutProducedText(const QKeyEvent &event) {
    BYTE keys[256]{};
    if (!event.nativeVirtualKey() || event.text().isEmpty() || !GetKeyboardState(keys))
        return false;
    wchar_t units[16]{};
    const int count = ToUnicodeEx(event.nativeVirtualKey(), event.nativeScanCode(),
                                  keys, units, 16, 4, GetKeyboardLayout(0));
    return count > 0 && count <= 16 && QString::fromWCharArray(units, count) == event.text();
}
#endif

vrs::Button logical(int key) {
    switch (key) {
    case Qt::Key_Return: return vrs::Button::Enter;
    case Qt::Key_Backtab: return vrs::Button::Tab;
    case Qt::Key_J: return vrs::Button::J;
    case Qt::Key_BracketLeft: return vrs::Button::BracketLeft;
    case Qt::Key_BracketRight: return vrs::Button::BracketRight;
    case Qt::Key_Backslash: return vrs::Button::Backslash;
    case Qt::Key_0: return vrs::Button::Num0;
    case Qt::Key_1: return vrs::Button::Num1;
    case Qt::Key_2: return vrs::Button::Num2;
    case Qt::Key_P: return vrs::Button::P;
    case Qt::Key_G: return vrs::Button::G;
    case Qt::Key_R: return vrs::Button::R;
    case Qt::Key_Space: return vrs::Button::Space;
    case Qt::Key_F12: return vrs::Button::F12;
    case Qt::Key_X: return vrs::Button::X;
    case Qt::Key_I: return vrs::Button::I;
    case Qt::Key_N: return vrs::Button::N;
    case Qt::Key_O: return vrs::Button::O;
    case Qt::Key_S: return vrs::Button::S;
    case Qt::Key_F: return vrs::Button::F;
    case Qt::Key_W: return vrs::Button::W;
    case Qt::Key_E: return vrs::Button::E;
    case Qt::Key_Q: return vrs::Button::Q;
    case Qt::Key_Tab: return vrs::Button::Tab;
    case Qt::Key_B: return vrs::Button::B;
    case Qt::Key_Z: return vrs::Button::Z;
    case Qt::Key_A: return vrs::Button::A;
    case Qt::Key_Home: return vrs::Button::Home;
    case Qt::Key_End: return vrs::Button::End;
    case Qt::Key_K: return vrs::Button::K;
    case Qt::Key_F1: return vrs::Button::F1;
    case Qt::Key_Y: return vrs::Button::Y;
    case Qt::Key_Escape: return vrs::Button::Escape;
    case Qt::Key_Enter: return vrs::Button::Enter;
    case Qt::Key_Delete: return vrs::Button::Delete;
    case Qt::Key_Backspace: return vrs::Button::Backspace;
    case Qt::Key_PageUp: return vrs::Button::PageUp;
    case Qt::Key_PageDown: return vrs::Button::PageDown;
    case Qt::Key_Up: return vrs::Button::ArrowUp;
    case Qt::Key_Down: return vrs::Button::ArrowDown;
    case Qt::Key_Left: return vrs::Button::ArrowLeft;
    case Qt::Key_Right: return vrs::Button::ArrowRight;
    default: return vrs::Button::Other;
    }
}

vrs::Input translate(const QKeyEvent &event, int page) {
    const auto mods = event.modifiers();
    bool ctrl = mods.testFlag(Qt::ControlModifier);
    bool meta = mods.testFlag(Qt::MetaModifier);
    bool alt = mods.testFlag(Qt::AltModifier);
#ifdef Q_OS_MACOS
    // Qt asigna ControlModifier a Cmd. El resolvedor espera teclas físicas.
    std::swap(ctrl, meta);
#elif defined(Q_OS_WIN)
    // El complemento windows puede representar AltGr como Ctrl+Alt.
    if (ctrl && alt && !meta && layoutProducedText(event)) {
        ctrl = false;
        alt = false;
    }
#endif
    const auto text = event.text().toUtf8();
    return {logical(shortcutKey(event)), ctrl, meta, alt,
            event.key() == Qt::Key_Backtab || mods.testFlag(Qt::ShiftModifier), size_t(page),
            rust::String(text.constData(), size_t(text.size()))};
}
}

// Solo interceptamos las acciones resueltas para el contexto del campo.
bool Window::eventFilter(QObject *object, QEvent *event) {
    auto *target = qobject_cast<QWidget *>(object);
    // El panel también recibe las teclas que sus controles dejan propagar.
    const bool propagated = event->type() == QEvent::KeyPress && target
        && target->objectName() == "panel" && target->isAncestorOf(focusWidget());
    if (target && !propagated && discardLateInput(*target, event))
        return true;
    if (event->type() != QEvent::KeyPress)
        return QMainWindow::eventFilter(object, event);
    const bool extension = shell->extensionControl(target);
    try {
        const auto &key = *static_cast<QKeyEvent *>(event);
        const auto directive = [&] {
            if (object->objectName() == "panel")
                return session->panel_key(translate(key, 1));
            if (object->objectName() == "files" || object->objectName() == "projectHeader")
                return session->explorer_key(translate(key, 1));
            if (extension)
                return session->extension_key(translate(key, 1));
            return session->search_key(translate(key, 1));
        }();
        if (directive.task == vrs::Task::Ignored)
            return false;
        // No refrescar el editor al alternar una barra desde un campo o el árbol.
        if (directive.task == vrs::Task::Secondary)
            shell->toggleSecondary();
        else
            perform(directive);
    } catch (const std::exception &error) {
        report(error);
    }
    return true;
}

bool Window::press(Editor &editor, const QKeyEvent &event) {
    if (event.key() == Qt::Key_Control || event.key() == Qt::Key_Shift
        || event.key() == Qt::Key_Meta || event.key() == Qt::Key_Alt || event.key() == Qt::Key_AltGr)
        return false;
    auto input = translate(event, editor.pageSize());
    try {
        const auto result = session->press(editor.token(), std::move(input));
        if (result.task == vrs::Task::Cut || (result.task == vrs::Task::Ignored
                && (event.matches(QKeySequence::Copy) || event.matches(QKeySequence::Cut)))) {
            auto *clipboard = QGuiApplication::clipboard();
            const bool cut = result.task == vrs::Task::Cut || event.matches(QKeySequence::Cut);
            ClipboardTransfer transfer(editor);
            const auto clip = session->prepare_copy(editor.token());
            const auto text = labelOf(clip.text);
            auto *data = new QMimeData;
            data->setText(text);
            data->setData(clipFormat, clip.line ? "1" : "0");
            // Qt adopta los datos. Una notificación puede cambiar el propietario
            // antes de que setMimeData devuelva el control.
            QPointer<QMimeData> pending(data);
            clipboard->setMimeData(data);
            const auto accepted = pending && clipboard->text() == text;
            if (!transfer.current())
                return true;
            if (accepted && pending) {
                session->copied(clip, cut);
                if (cut)
                    refresh(true);
            } else if (cut) {
                report(std::runtime_error("El portapapeles no confirmó el texto. Se canceló el corte."));
            }
            return true;
        }
        if (result.task == vrs::Task::Ignored) {
            if (!event.matches(QKeySequence::Paste))
                return false;
            ClipboardTransfer transfer(editor);
            const auto target = session->clip_target(editor.token());
            const QPointer<const QMimeData> source(QGuiApplication::clipboard()->mimeData());
            if (!source)
                return true;
            const auto mode = clipMode(*source);
            if (!source)
                return true;
            const auto bytes = source->text().toUtf8();
            if (transfer.current() && source && !bytes.isEmpty()) {
                session->paste(target, rust::Str(bytes.constData(), size_t(bytes.size())), mode);
                refresh(true);
            }
            return true;
        }
        perform(result);
    } catch (const std::exception &error) {
        report(error);
    }
    return true;
}

void Window::pastePrimary(Editor &editor, vrs::Point point) {
    try {
        ClipboardTransfer transfer(editor);
        const auto target = session->clip_target(editor.token());
        const auto bytes = QGuiApplication::clipboard()->text(QClipboard::Selection).toUtf8();
        if (transfer.current() && !bytes.isEmpty()) {
            session->paste_primary(target, point, rust::Str(bytes.constData(), size_t(bytes.size())));
            refresh(true);
        }
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::publishPrimary(size_t token) {
    try {
        const auto selected = labelOf(session->primary_selection(token));
        if (!selected.isEmpty())
            QGuiApplication::clipboard()->setText(selected, QClipboard::Selection);
    } catch (const std::exception &error) {
        report(error);
    }
}

bool Window::selectAt(size_t token, vrs::Point position, bool extend) {
    try {
        session->point(token, position, extend);
        refresh(false);
        return true;
    } catch (const std::exception &error) {
        report(error);
        return false;
    }
}

bool Window::selectSpan(size_t token, vrs::Point anchor, vrs::Point head, vrs::PointerSpan span) {
    try {
        session->select_span(token, anchor, head, span);
        refresh(false);
        return true;
    } catch (const std::exception &error) {
        report(error);
        return false;
    }
}

void Window::commit(size_t token, const QString &text) {
    const auto bytes = text.toUtf8();
    try {
        session->insert(token, rust::Str(bytes.constData(), size_t(bytes.size())));
        refresh(true);
    } catch (const std::exception &error) {
        report(error);
    }
}

void Window::apply(size_t token, int start, int end, bool replace, const QString &text) {
    if (start < 0 || end < 0)
        return;
    const auto bytes = text.toUtf8();
    try {
        session->apply_range(token, size_t(start), size_t(end), replace,
                             rust::Str(bytes.constData(), size_t(bytes.size())));
        refresh(true);
    } catch (const std::exception &error) {
        report(error);
    }
}
