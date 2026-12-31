#include "file_rows.h"
#include "controls.h"
#include "picker_feedback.h"
#include <QAccessible>
#include <QDir>
#include <QListWidget>
#include <QPainter>
#include <QTextLayout>
#include <algorithm>

namespace {
constexpr int identity = Qt::UserRole + 1;

// La ruta visible sigue disponible como texto accesible. La identidad viene de Rust.
// La presentación mueve la carpeta detrás del nombre sin recalcular la búsqueda.
struct Parts {
    QString name;
    QString folder;
    QList<QTextLayout::FormatRange> nameMarks;
    QList<QTextLayout::FormatRange> folderMarks;
};

int drawPart(QPainter *p, QRect rect, const QString &text, const QList<QTextLayout::FormatRange> &marks) {
    if (rect.width() <= 0 || text.isEmpty())
        return 0;
    const auto title = p->fontMetrics().elidedText(text, Qt::ElideRight, rect.width());
    QTextLayout layout(title, p->font(), p->device());
    layout.setFormats(marks);
    layout.beginLayout();
    auto line = layout.createLine();
    if (line.isValid())
        line.setLineWidth(rect.width());
    layout.endLayout();
    if (!line.isValid())
        return 0;
    line.draw(p, QPointF(rect.left(), rect.top() + (rect.height() - line.height()) / 2));
    return qCeil(line.naturalTextWidth());
}

void drawSymbol(QPainter *p, const QString &name, QPoint center) {
    p->save();
    p->translate(center);
    p->setRenderHint(QPainter::Antialiasing);
    p->setPen(QColor("#82929a"));
    if (name.endsWith(".rs", Qt::CaseInsensitive)) {
        p->drawEllipse(QPoint(0, 0), 5, 5);
        auto font = p->font();
        font.setPixelSize(9);
        font.setBold(true);
        p->setFont(font);
        p->drawText(QRect(-6, -6, 13, 13), Qt::AlignCenter, "R");
    } else {
        for (int i = 0; i < 4; ++i)
            p->drawLine(-4, i * 2 - 3, 3 - 3 * (i % 2), i * 2 - 3);
    }
    p->restore();
}

class SideButton final : public QToolButton {
public:
    SideButton(QWidget *parent, const QString &name) : QToolButton(parent) {
        setObjectName(name);
    }

private:
    void paintEvent(QPaintEvent *event) override {
        QToolButton::paintEvent(event);
        QPainter painter(this);
        painter.setRenderHint(QPainter::Antialiasing);
        painter.setPen(QPen(Qt::white, 1));
        painter.drawRoundedRect(QRectF(3.5, 4.5, 13.5, 13), 2, 2);
        painter.drawLine(QPointF(10.25, 5), QPointF(10.25, 17));
    }
};
}

FileRows::FileRows(QListWidget *view, const std::function<void()> &openBeside,
                   const std::function<void(int)> &forget)
    : PickerRows(view, new SideButton(view->parentWidget(), "openBeside"),
                 new SideButton(view->parentWidget(), "openHoveredBeside"),
                 tr("Open %1 to the Side"), PickerFeedback::sideHint(), openBeside) {
    addTrailingAction(tr("Remove %1 from Recently Opened"), tr("Remove from Recently Opened"), forget);
}

static Parts highlighted(const QString &path, const vrs::FileRow &entry) {
    const auto split = path.lastIndexOf(QDir::separator());
    Parts parts;
    parts.name = path.mid(split + 1);
    if (split >= 0)
        parts.folder = path.left(split);
    QTextCharFormat emphasis;
    emphasis.setForeground(QColor("#2aaaff"));
    emphasis.setFontWeight(QFont::Bold);
    for (const auto &mark : entry.marks) {
        const auto start = qsizetype(mark.start);
        const auto end = start + qsizetype(mark.length);
        if (start < split)
            parts.folderMarks.append({int(start), int(std::min(end, split) - start), emphasis});
        const auto nameStart = std::max(start, split + 1);
        if (end > nameStart)
            parts.nameMarks.append({int(nameStart - split - 1), int(end - nameStart), emphasis});
    }
    return parts;
}

bool FileRows::waiting() const {
    return list->count() && list->isRowHidden(0);
}

void FileRows::replace(const vrs::Matches &matches, bool keepSelection, bool history) {
    trailingVisible = history;
    // Conservar los objetos accesibles si al escribir solo cambia el resaltado.
    // Invalidar siempre los clics iniciados en una generación anterior.
    cancelPress();
    int i = 0;
    const auto previous = keepSelection && list->currentItem()
        ? list->currentItem()->data(identity) : QVariant();
    // Si un lote desplazó la ruta seleccionada fuera del límite, esperar
    // otro gesto antes de abrir un resultado diferente.
    int current = keepSelection ? -1 : 0;
    for (const auto &entry : matches.rows) {
        const auto path = labelOf(entry.label);
        auto *item = list->item(i);
        if (!item)
            item = new QListWidgetItem(list);
        if (item->text() != path) {
            item->setText(path);
            item->setToolTip(path);
            item->setData(Qt::AccessibleTextRole, path);
        }
        item->setData(Qt::UserRole, QVariant::fromValue(highlighted(path, entry)));
        const auto id = QVariant::fromValue(qulonglong(entry.id));
        item->setData(identity, id);
        if (item->isHidden()) {
            item->setFlags(QListWidgetItem().flags());
            item->setHidden(false);
        }
        if (previous == id)
            current = i;
        ++i;
    }
    if (!i) {
        clear(matches.pending);
        return;
    }
    // Si la selección desaparece, setCurrentRow anunciará la nueva fila.
    if (list->currentRow() >= i)
        list->selectionModel()->reset();
    while (list->count() > i)
        delete list->takeItem(list->count() - 1);
    list->setCurrentRow(current);
    refreshButtons();
}

void FileRows::clear(bool pending) {
    if (!list->count() || (pending && waiting()))
        return;
    // La notificación de deselección por fila llegaría a AT-SPI después de
    // destruirla. Notificar la selección vacía en la lista que sigue viva.
    const bool hadSelection = list->currentRow() >= 0;
    list->selectionModel()->reset();
    if (pending) {
        // Un lote vacío durante el inventario no es el resultado final.
        // Orca aún puede consultar la primera fila de recientes. Conservar
        // solo su índice, sin ruta, selección ni acciones disponibles.
        while (list->count() > 1)
            delete list->takeItem(list->count() - 1);
        auto *row = list->item(0);
        row->setHidden(true);
        row->setFlags(Qt::NoItemFlags);
        for (int role : {Qt::DisplayRole, Qt::ToolTipRole, Qt::AccessibleTextRole, Qt::UserRole})
            row->setData(role, {});
        row->setData(identity, {});
        refreshButtons();
    } else {
        list->clear();
    }
    if (hadSelection) {
        QAccessibleEvent changed(list, QAccessible::SelectionWithin);
        QAccessible::updateAccessibility(&changed);
    }
}

QSize FileRows::sizeHint(const QStyleOptionViewItem &, const QModelIndex &) const {
    return {100, 22};
}

void FileRows::paint(QPainter *p, const QStyleOptionViewItem &option, const QModelIndex &index) const {
    const auto parts = index.data(Qt::UserRole).value<Parts>();
    const auto rect = option.rect;
    const bool active = option.state.testFlag(QStyle::State_Selected);
    p->save();
    p->setClipRect(rect, Qt::IntersectClip);
    if (active || pointed(index)) {
        p->setPen(Qt::NoPen);
        p->setBrush(QColor(active ? "#04395e" : "#2b2b2b"));
        p->drawRoundedRect(rect, 4, 4);
    }
    drawSymbol(p, parts.name, {rect.left() + 18, rect.center().y()});
    auto text = rect.adjusted(31, 0, trailingVisible ? -50 : -26, 0);
    auto font = option.font;
    if (trailingVisible && index.row() == 0 && text.width() > 300) {
        font.setPixelSize(11);
        p->setFont(font);
        p->setPen(QColor(active ? "#fff" : "#ccc"));
        const auto label = tr("recently opened");
        p->drawText(text, Qt::AlignVCenter | Qt::AlignRight, label);
        text.adjust(0, 0, -p->fontMetrics().horizontalAdvance(label) - 10, 0);
    }
    font.setPixelSize(13);
    p->setFont(font);
    p->setPen(QColor(active ? "#fff" : "#ccc"));
    const int width = drawPart(p, text, parts.name, parts.nameMarks);
    text.adjust(width + 5, 0, 0, 0);
    font.setPixelSize(12);
    p->setFont(font);
    p->setPen(QColor(active ? "#fff" : "#a0a0a0"));
    drawPart(p, text, parts.folder, parts.folderMarks);
    p->restore();
}
