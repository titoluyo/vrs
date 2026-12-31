#include "editor_status.h"
#include "controls.h"
#include "window.h"
#include "editor.h"
#include <QKeyEvent>
#include <QMenu>

EditorStatus::EditorStatus(Window &window)
    : QWidget(&window), owner(window), position(new QToolButton(this)),
      indentation(new QToolButton(this)), details(new QLabel(this)) {
    position->setObjectName("cursorStatus");
    position->setFocusPolicy(Qt::StrongFocus);
    position->installEventFilter(this);
    position->setToolTip(tr("Ir a la línea o columna"));
    position->setCursor(Qt::PointingHandCursor);
    connect(position, &QToolButton::clicked, this, [this] {
        position->setFocus();
        owner.command("workbench.action.gotoLine");
    });
    indentation->setObjectName("indentationStatus");
    indentation->setFocusPolicy(Qt::StrongFocus);
    indentation->installEventFilter(this);
    indentation->setToolTip(tr("Cambiar la sangría del documento"));
    indentation->setCursor(Qt::PointingHandCursor);
    connect(indentation, &QToolButton::clicked, this, [this] {
        auto *menu = new QMenu(indentation);
        menu->setAttribute(Qt::WA_DeleteOnClose);
        for (bool spaces : {true, false}) {
            auto *choices = menu->addMenu(spaces ? tr("Indent Using Spaces") : tr("Indent Using Tabs"));
            for (size_t width : {2u, 4u, 8u}) {
                auto *action = choices->addAction(QString::number(qulonglong(width)));
                connect(action, &QAction::triggered, this, [this, view = token, spaces, width] {
                    owner.setIndentation(view, spaces, width);
                });
            }
        }
        menu->addSeparator();
        for (bool spaces : {true, false}) {
            auto *action = menu->addAction(spaces ? tr("Convert Indentation to Spaces")
                                                  : tr("Convert Indentation to Tabs"));
            connect(action, &QAction::triggered, this, [this, view = token, spaces] {
                if (view == token)
                    owner.command(spaces ? "editor.action.indentationToSpaces"
                                         : "editor.action.indentationToTabs");
            });
        }
        menu->popup(indentation->mapToGlobal(QPoint(0, -menu->sizeHint().height())));
    });
    details->setTextFormat(Qt::PlainText);
    details->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Preferred);
    details->setMinimumWidth(1);
    auto *layout = arrange<QHBoxLayout>(this);
    layout->addWidget(position);
    layout->addWidget(indentation);
    layout->addWidget(details);
#ifdef Q_OS_LINUX
    auto uiFont = font();
    uiFont.setFamilies({QStringLiteral("Noto Sans"), uiFont.family()});
    position->setFont(uiFont);
    indentation->setFont(uiFont);
    // Evitar sumar dos veces el margen entre botones contiguos.
    indentation->setStyleSheet("padding:2px 0;");
    details->setFont(uiFont);
    // Compensar la línea base de Noto Sans y el margen de QStatusBar en Linux.
    layout->setContentsMargins(0, 0, 4, 2);
#else
    layout->setSpacing(4);
#endif
    setStyleSheet("QToolButton, QLabel {font-size:12px;}"
                  "QToolButton {border:1px solid transparent; padding:2px 6px; border-radius:3px;}"
                  "QToolButton:hover {background:#333;}"
                  "QToolButton:focus {border-color:#0078d4;}");
}

bool EditorStatus::eventFilter(QObject *object, QEvent *event) {
    if ((object != position && object != indentation) || event->type() != QEvent::KeyPress)
        return false;
    const auto *key = static_cast<QKeyEvent *>(event);
    if (key->key() == Qt::Key_Return || key->key() == Qt::Key_Enter) {
        static_cast<QToolButton *>(object)->click();
        return true;
    }
    if (key->key() == Qt::Key_Escape) {
        for (int i = 0; i < owner.groupCount(); ++i) {
            if (auto *editor = owner.editorAt(i); editor && editor->activeView() && editor->isVisible()) {
                editor->setFocus();
                return true;
            }
        }
    }
    return false;
}

void EditorStatus::sync(const vrs::Pane &pane) {
    setVisible(!pane.blank);
    if (pane.blank)
        return;
    auto label = tr("Ln %1, Col %2").arg(qulonglong(pane.head.row + 1))
                                    .arg(qulonglong(pane.status_column + 1));
    if (pane.selected_scalars)
        label += tr(" (%1 selected)").arg(qulonglong(pane.selected_scalars));
    if (position->text() != label) {
        position->setText(label);
        position->setAccessibleName(label + " · " + position->toolTip());
    }
    const auto &state = pane.state;
    const auto progress = state.indexed < state.bytes
        ? tr("Indexando %1 %").arg(int(100.0 * state.indexed / state.bytes))
        : labelOf(pane.eol);
    const auto language = labelOf(pane.language);
    token = pane.token;
    const auto indent = (pane.insert_spaces ? tr("Spaces: %1") : tr("Tab Size: %1"))
                            .arg(qulonglong(pane.tab_size));
    if (indentation->text() != indent) {
        indentation->setText(indent);
        indentation->setAccessibleName(indent + " · " + indentation->toolTip());
    }
    details->setText(tr("   UTF-8     %1     { }   %2")
        .arg(progress, language == "plaintext" ? tr("Plain Text") : language));
}
