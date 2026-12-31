#include "tabs.h"
#include <QAccessible>
#include <QHoverEvent>
#include <QMouseEvent>
#include <QPainter>
#include <QProxyStyle>
#include <QRegion>
#include <QStyleOptionTab>
#include <QToolButton>
#include <algorithm>

namespace {
constexpr int minimumTabWidth = 85;
// El estilo de QTabBar cambia el margen del cierre entre versiones de Qt.
// Dejar que Qt mueva el botón real al seleccionar y desplazar las pestañas.
class TabStyle final : public QProxyStyle {
public:
    QRect subElementRect(SubElement element, const QStyleOption *option,
                         const QWidget *widget) const override {
        if (element == SE_TabBarScrollLeftButton || element == SE_TabBarScrollRightButton) {
            // QTabBar aplica el ancho del estilo al colocar cada flecha. En
            // macOS los orígenes nativos pueden dejar un botón sobre el otro.
            // Reservar dos franjas contiguas con la misma métrica que usa Qt.
            const auto *style = widget ? widget->style() : this;
            const int width = style->pixelMetric(PM_TabBarScrollButtonWidth, option, widget);
            const auto bar = option->rect;
            const int count = element == SE_TabBarScrollLeftButton ? 2 : 1;
            const QRect button(bar.right() + 1 - count * width, bar.top(), width, bar.height());
            return visualRect(option->direction, bar, button);
        }
        if (element == SE_TabBarTabRightButton) {
            if (const auto *tab = qstyleoption_cast<const QStyleOptionTab *>(option))
                return alignedRect(tab->direction, Qt::AlignRight | Qt::AlignVCenter,
                                   tab->rightButtonSize, tab->rect.adjusted(5, 0, -5, 0));
        }
        return QProxyStyle::subElementRect(element, option, widget);
    }
};
}

Tabs::Tabs(QWidget *parent, size_t group) : QTabBar(parent), group(group) {
    auto *style = new TabStyle;
    style->setParent(this);
    setStyle(style);
    setAttribute(Qt::WA_Hover);
    setExpanding(false);
    setUsesScrollButtons(true);
    // Con cero Qt vuelve a usar el mínimo del estilo en cada grupo.
    // Reservar una pestaña corta y desplazar los títulos que no caben.
    setMinimumWidth(minimumTabWidth);
    // Aquí solo existen los controles de desplazamiento de QTabBar.
    // Evitar recorrer todos los cierres en cada consulta del lector.
    for (auto *button : findChildren<QToolButton *>(Qt::FindDirectChildrenOnly))
        scrollButtons.append(button);
    setFocusPolicy(Qt::NoFocus);
    setAccessibleName(tr("Pestañas del grupo"));
    setDrawBase(false);
}

bool Tabs::event(QEvent *event) {
    // QTabBar invalida las regiones al entrar, cambiar de pestaña o salir.
    // Consultar la geometría vigente incluso si cambia el orden bajo el puntero.
    if (event->type() == QEvent::HoverEnter || event->type() == QEvent::HoverMove)
        hoverPosition = static_cast<QHoverEvent *>(event)->position().toPoint();
    else if (event->type() == QEvent::HoverLeave || event->type() == QEvent::Hide)
        hoverPosition = {-1, -1};
    return QTabBar::event(event);
}

QRect Tabs::tabArea() const {
    // tabAt y tabRect incluyen la parte desplazada y la que queda bajo
    // las flechas, incluso cuando una de ellas está deshabilitada.
    QRegion covered;
    for (const auto &button : scrollButtons) {
        if (button && button->isVisibleTo(this))
            covered += QRect(button->x(), 0, button->width(), height());
    }
    // Las flechas pueden solaparse y ocupar todo el ancho de un grupo.
    return covered.isEmpty() ? rect() : (QRegion(rect()) - covered).boundingRect();
}

QWidget *Tabs::scrollButtonAt(QPoint point) const {
    for (const auto &button : scrollButtons) {
        if (button && button->isVisibleTo(this) && button->geometry().contains(point))
            return button;
    }
    return nullptr;
}

int Tabs::visibleTabAt(QPoint point) const {
    return tabArea().contains(point) ? tabAt(point) : -1;
}

bool Tabs::pointsAt(const QWidget *close) const {
    const int index = visibleTabAt(hoverPosition);
    return index >= 0 && tabButton(index, RightSide) == close;
}

void Tabs::mousePressEvent(QMouseEvent *event) {
    closingToken.clear();
    if (event->button() != Qt::MiddleButton)
        return QTabBar::mousePressEvent(event);
    // QTabBar también emite tabBarClicked al presionar el botón central.
    const int index = visibleTabAt(event->position().toPoint());
    if (index >= 0 && isTabEnabled(index))
        closingToken = tabData(index);
    event->accept();
}

void Tabs::mouseDoubleClickEvent(QMouseEvent *event) {
    if (event->button() != Qt::MiddleButton)
        return QTabBar::mouseDoubleClickEvent(event);
    // La segunda pulsación no debe fijar la pestaña que ocupa el hueco.
    mousePressEvent(event);
}

void Tabs::mouseReleaseEvent(QMouseEvent *event) {
    if (event->button() != Qt::MiddleButton)
        return QTabBar::mouseReleaseEvent(event);
    event->accept();
    const int index = visibleTabAt(event->position().toPoint());
    const bool close = index >= 0 && isTabEnabled(index) && closingToken.isValid()
        && closingToken == tabData(index);
    closingToken.clear();
    if (close)
        emit tabCloseRequested(index);
}

void Tabs::setLabel(int index, const QString &name, const QString &detail) {
    auto *button = tabButton(index, RightSide);
    button->setProperty("detail", detail);
    auto caption = detail.isEmpty() ? name : name + ' ' + detail;
    // QTabBar interpreta un & aislado como un atajo, incluso con pintura propia.
    caption.replace("&", "&&");
    if (tabText(index) == caption)
        return;
    setTabText(index, caption);
    if (QAccessible::isActive()) {
        QAccessibleEvent event(item(index), QAccessible::NameChanged);
        QAccessible::updateAccessibility(&event);
    }
}

QString Tabs::label(int index) const {
    return tabText(index).replace("&&", "&");
}

// La pestaña y su editor identifican la misma vista. Con nombres distintos
// Orca interpreta la selección de la pestaña como otro cambio de foco.
QString Tabs::editorName(int index) const {
    const auto id = QString::number(qulonglong(group));
    return index < 0 ? tr("Editor de texto, grupo %1").arg(id)
                     : tr("Editor de texto %1, grupo %2").arg(label(index), id);
}

QSize Tabs::tabSizeHint(int i) const {
    return {std::clamp(fontMetrics().horizontalAdvance(label(i)) + 58, minimumTabWidth, 240), 32};
}

void Tabs::paintEvent(QPaintEvent *) {
    QPainter painter(this);
    const auto visible = tabArea();
    painter.setClipRect(visible);
    const int hovered = visibleTabAt(hoverPosition);
    for (int i = 0; i < count(); ++i) {
        const auto box = tabRect(i);
        if (!box.intersects(visible))
            continue;
        const bool selected = i == currentIndex();
        if (selected || hovered == i) {
            painter.setRenderHint(QPainter::Antialiasing);
            painter.setPen(Qt::NoPen);
            painter.setBrush(QColor(selected ? "#1f1f1f" : "#353535"));
            if (selected)
                painter.drawRoundedRect(box.adjusted(0, 0, 0, 6), 6, 6);
            else
                painter.drawRoundedRect(box.adjusted(2, 1, -2, 0), 5, 5);
            painter.setRenderHint(QPainter::Antialiasing, false);
        }
        auto font = this->font();
        const auto *button = tabButton(i, RightSide);
        font.setItalic(button && button->property("preview").toBool());
        painter.setFont(font);
        painter.setPen(QColor(selected ? "#cccccc" : "#aaaaaa"));
        const auto area = box.adjusted(28, 2, -24, 0);
        const auto detail = button ? button->property("detail").toString() : QString();
        auto name = label(i);
        if (!detail.isEmpty())
            name.chop(detail.size() + 1);
        const auto metrics = painter.fontMetrics();
        const int gap = 6;
        const int reserved = detail.isEmpty() ? 0
            : std::min(area.width() / 2, metrics.horizontalAdvance(detail) + gap);
        const auto title = metrics.elidedText(name, Qt::ElideMiddle, area.width() - reserved);
        painter.drawText(area, Qt::AlignVCenter, title);
        if (!detail.isEmpty()) {
            auto folder = area;
            folder.setLeft(area.left() + metrics.horizontalAdvance(title) + gap);
            font.setPixelSize(12);
            painter.setFont(font);
            painter.setPen(QColor(selected ? "#aaaaaa" : "#999999"));
            painter.drawText(folder, Qt::AlignVCenter,
                painter.fontMetrics().elidedText(detail, Qt::ElideMiddle, folder.width()));
        }
        const auto icon = box.topLeft() + QPoint(14, 13);
        painter.drawLine(icon, icon + QPoint(7, 0));
        painter.drawLine(icon + QPoint(0, 2), icon + QPoint(3, 2));
        painter.drawLine(icon + QPoint(0, 5), icon + QPoint(7, 5));
        painter.drawLine(icon + QPoint(0, 8), icon + QPoint(5, 8));
    }
}
