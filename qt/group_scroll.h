#pragma once
#include <QPointer>
#include <QScrollArea>
#include <QScrollBar>
#include <QSplitter>
#include <algorithm>

// El ancho de los grupos puede superar el de la pantalla. Confinar el
// desplazamiento al área central sin mover el texto de ninguna vista.
class GroupScroll final : public QScrollArea {
public:
    explicit GroupScroll(QSplitter *groups) : groups(groups) {
        setFrameShape(QFrame::NoFrame);
        setFocusPolicy(Qt::NoFocus);
        setWidgetResizable(true);
        setWidget(groups);
        // Qt todavía está ajustando la posición cuando anuncia el intervalo.
        connect(horizontalScrollBar(), &QScrollBar::rangeChanged, this,
                [this] { follow(); }, Qt::QueuedConnection);
    }

    void reveal(QWidget &editor) {
        active = editor.parentWidget();
        // Al cerrar una vista inactiva cambia el número de grupos sin mover el foco.
        const int count = std::min(groups->count(), 2);
        if (count != reserved) {
            reserved = count;
            setMinimumWidth(count * active->minimumSizeHint().width());
        }
        follow();
    }

private:
    void follow() {
        if (horizontalScrollBar()->maximum() && active && active->parentWidget() == widget())
            ensureWidgetVisible(active, 0, 0);
    }

    QSplitter *const groups;
    QPointer<QWidget> active;
    int reserved = 0;
};
