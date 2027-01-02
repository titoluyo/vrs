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

    // Una división no debe aumentar el mínimo de la ventana. Si hay sitio
    // para dos grupos, el reparto de columnas les da preferencia.
    int preferredWidth() const {
        return std::min(groups->count(), 2) * minimumWidth();
    }

    bool reveal(QWidget &editor) {
        const bool changed = active != editor.parentWidget();
        active = editor.parentWidget();
        setMinimumWidth(active->minimumSizeHint().width());
        follow();
        return changed;
    }

private:
    void follow() {
        if (horizontalScrollBar()->maximum() && active && active->parentWidget() == widget())
            ensureWidgetVisible(active, 0, 0);
    }

    QSplitter *const groups;
    QPointer<QWidget> active;
};
