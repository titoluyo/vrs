#pragma once
#include "group.h"
#include <QAccessible>
#include <QTimer>

// AT-SPI puede consultar una vista varios cierres después de ObjectHide.
// Una ventana oculta separa esas identidades del árbol del editor abierto.
class RetiredGroups final : public QWidget {
public:
    explicit RetiredGroups(QWidget *owner) : QWidget(owner, Qt::Window) {
        hide();
        idle.setSingleShot(true);
        connect(&idle, &QTimer::timeout, this, [this] {
            while (!pending.isEmpty())
                pending.takeFirst()->deleteLater();
        });
    }

    void retire(Group *group) {
        group->retire(this);
        if (!QAccessible::isActive()) {
            group->deleteLater();
            return;
        }
        // Limitar tanto las ráfagas continuas como los grupos tras la última
        // consulta. El editor retirado ya no tiene acciones ni diseños de texto.
        constexpr int limit = 15;
        if (pending.size() >= limit)
            pending.takeFirst()->deleteLater();
        pending.append(group);
        idle.start(5000);
    }

private:
    QList<Group *> pending;
    QTimer idle;
};
