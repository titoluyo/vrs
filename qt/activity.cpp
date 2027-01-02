#include "shell.h"
#include "controls.h"
#include "window.h"
#include <QPainter>
#include <QPainterPath>

namespace {
// El contorno se pinta dentro de la barra para no mover los botones ni
// alterar el ancho del editor al mostrar, ocultar o cambiar de lado la vista.
class ActivityBar final : public QWidget {
public:
    explicit ActivityBar(Shell &owner) : QWidget(&owner), shell(owner) {
        setFixedWidth(44);
    }

protected:
    void paintEvent(QPaintEvent *) override {
        QPainter painter(this);
        painter.setRenderHint(QPainter::Antialiasing);
        painter.setPen(QPen(QColor("#252526"), 1));
        const QRectF bounds = QRectF(rect()).adjusted(0.5, 0.5, -0.5, -0.5);
        if (!shell.primaryVisible()) {
            painter.drawRoundedRect(bounds, 7.5, 7.5);
            return;
        }
        if (geometry().center().x() > shell.width() / 2) {
            painter.translate(width(), 0);
            painter.scale(-1, 1);
        }
        // El lado contiguo al explorador termina en dos esquinas rectas.
        painter.drawRoundedRect(bounds.adjusted(0, 0, 8, 0), 7.5, 7.5);
        painter.drawLine(bounds.topRight(), bounds.bottomRight());
    }

private:
    Shell &shell;
};

// Trazos propios en una cuadrícula lógica de 24 px.
enum class Symbol { Files, Search, Branch, Run, Extensions, Profile, Settings };

QPixmap glyph(Symbol symbol, bool active) {
    QPixmap image(48, 48);
    image.fill(Qt::transparent);
    QPainter p(&image);
    p.scale(2., 2.);
    p.setRenderHint(QPainter::Antialiasing);
    p.setPen(QPen(QColor(active ? "#ccc" : "#888"), 1.4,
                  Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    switch (symbol) {
    case Symbol::Files:
        p.drawRoundedRect(6, 1, 14, 19, 2, 2);
        p.drawPolyline(QPolygon({{3, 5}, {3, 23}, {16, 23}}));
        p.drawPolyline(QPolygon({{13, 2}, {13, 8}, {20, 8}}));
        break;
    case Symbol::Search:
        p.drawEllipse(QPoint(10, 10), 7, 7);
        p.drawLine(15, 15, 22, 22);
        break;
    case Symbol::Branch:
        for (auto point : {QPoint(7, 4), QPoint(17, 8), QPoint(7, 20)})
            p.drawEllipse(point, 3, 3);
        p.drawLine(7, 7, 7, 17);
        p.drawPolyline(QPolygon({{17, 11}, {17, 13}, {7, 16}}));
        break;
    case Symbol::Run:
        p.drawPolygon(QPolygon({{5, 3}, {21, 12}, {5, 21}}));
        break;
    case Symbol::Extensions:
        for (auto point : {QPoint(2, 4), QPoint(2, 13), QPoint(11, 13)})
            p.drawRect(QRect(point, QSize(9, 9)));
        p.drawPolygon(QPolygon({{16, 1}, {22, 7}, {16, 13}, {10, 7}}));
        break;
    case Symbol::Profile:
        p.drawEllipse(QPoint(12, 12), 11, 11);
        p.drawEllipse(QPoint(12, 8), 3, 3);
        p.drawRoundedRect(6, 14, 12, 5, 2, 2);
        break;
    case Symbol::Settings:
        p.translate(12, 12);
        p.drawEllipse(QPoint(0, 0), 3, 3);
        p.drawEllipse(QPoint(0, 0), 8, 8);
        for (int i = 0; i < 8; ++i) {
            p.drawLine(8, 0, 11, 0);
            p.rotate(45);
        }
        break;
    }
    p.end();
    return image;
}

QIcon icon(Symbol symbol) {
    const auto dim = glyph(symbol, false);
    QIcon result(dim);
    result.addPixmap(dim, QIcon::Disabled);
    result.addPixmap(glyph(symbol, true), QIcon::Normal, QIcon::On);
    return result;
}
}

QWidget *Shell::activityBar(Window &window) {
    auto *bar = new ActivityBar(*this);
    auto *column = arrange<QVBoxLayout>(bar);
    auto add = [bar, column](Symbol symbol, const QString &name) {
        auto *button = tool(bar, {}, name);
        button->setFixedSize(32, 32);
        button->setIcon(icon(symbol));
        button->setIconSize({24, 24});
        button->setEnabled(symbol == Symbol::Files);
        column->addSpacing(6);
        column->addWidget(button, 0, Qt::AlignHCenter);
        column->addSpacing(6);
        return button;
    };
    auto sideButton = [this, &add, &window](Symbol symbol, const QString &label, const char *command) {
        auto *button = add(symbol, label);
        button->setEnabled(true);
        button->setCheckable(true);
        button->setStyleSheet("QToolButton:checked {background:#353535; border-radius:4px;}");
        connect(button, &QToolButton::clicked, this, [this, button, command, &window] {
            window.command(activeButton() == button ? "workbench.action.toggleSidebarVisibility" : command);
            syncActivity();
        });
        return button;
    };
    filesButton = sideButton(Symbol::Files, tr("Explorador"), "workbench.view.explorer");
    filesButton->setObjectName("activityFiles");
    searchButton = sideButton(Symbol::Search, tr("Buscar"), "workbench.action.findInFiles");
    searchButton->setObjectName("activitySearch");
    add(Symbol::Branch, tr("Control de versiones"));
    add(Symbol::Run, tr("Ejecutar"));
    extensionsButton = sideButton(Symbol::Extensions, tr("Extensiones"), "workbench.view.extensions");
    extensionsButton->setObjectName("activityExtensions");
    column->addStretch();
    add(Symbol::Profile, tr("Cuentas"));
    add(Symbol::Settings, tr("Administrar"));
    return bar;
}
