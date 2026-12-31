#include "keybindings.h"
#include "controls.h"
#include "picker_rows.h"
#include <QClipboard>
#include <QJsonDocument>
#include <QJsonObject>
#include <QKeyEvent>
#include <QApplication>
#include <QFontDatabase>
#include <QHeaderView>
#include <QPainter>
#include <QPainterPath>
#include <QListWidget>
#include <QTextLayout>
#include <QStyledItemDelegate>
#include <algorithm>

namespace {
// El modelo sigue exponiendo el texto completo al lector de pantalla.
class Title final : public QStyledItemDelegate {
public:
    using QStyledItemDelegate::QStyledItemDelegate;
    void paint(QPainter *p, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
        auto cell = option;
        cell.rect.adjust(47, 0, 0, 0);
        QStyledItemDelegate::paint(p, cell, index);
    }
};

// La tabla y la paleta comparten la representación de cada secuencia.
int drawKeys(QPainter *p, const QFontMetrics &metrics, const QString &shortcut, int x, int y,
             int matched = 0, QStyle::State state = {}) {
    const bool selected = state.testFlag(QStyle::State_Selected);
    const bool active = selected || state.testFlag(QStyle::State_MouseOver);
    const QColor ink(selected ? "#fff" : "#ccc");
    for (const auto &stroke : shortcut.split(' ')) {
        bool first = true;
        for (const auto &key : stroke.split('+')) {
            if (!first) {
                if (p) {
                    p->setPen(ink);
                    p->drawText(QRect(x, y, 12, 18), Qt::AlignCenter, "+");
                }
                x += 12;
            }
            first = false;
            const int width = std::max(24, metrics.horizontalAdvance(key) + 10);
            if (p) {
                const QRect box(x, y, width, 18);
                p->setPen(active ? QColor(255, 255, 255, 76) : QColor("#3b3b3b"));
                p->setBrush(active ? QColor(Qt::transparent) : QColor("#303030"));
                if (active)
                    p->drawRoundedRect(QRectF(box).adjusted(0.5, 0.5, -0.5, -0.5), 2, 2);
                else
                    p->drawRoundedRect(box, 2, 2);
                p->setPen(matched > 0 ? QColor("#2aaaff") : ink);
                p->drawText(box, Qt::AlignCenter, key);
            }
            x += width;
        }
        x += 10;
        --matched;
    }
    return x;
}

class Keys final : public QStyledItemDelegate {
public:
    using QStyledItemDelegate::QStyledItemDelegate;

    void paint(QPainter *p, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
        QStyleOptionViewItem row(option);
        initStyleOption(&row, index);
        const auto shortcut = row.text;
        row.text.clear();
        auto *style = row.widget ? row.widget->style() : QApplication::style();
        style->drawControl(QStyle::CE_ItemViewItem, &row, p, row.widget);
        p->save();
        p->setClipRect(row.rect, Qt::IntersectClip);
        auto font = row.font;
        font.setPixelSize(11);
        p->setFont(font);
        p->setRenderHint(QPainter::Antialiasing);
        if (!shortcut.isEmpty())
            drawKeys(p, p->fontMetrics(), shortcut, row.rect.left() + 4, row.rect.top() + 3,
                     index.data(Qt::UserRole).toInt());
        p->restore();
    }
};

constexpr int Marks = Qt::UserRole + 1;
constexpr int Similar = Qt::UserRole + 5;
constexpr int Recent = Qt::UserRole + 3;
constexpr int Section = Qt::UserRole + 4;
constexpr int CommandId = Qt::UserRole + 2;

class ShortcutButton final : public QToolButton {
public:
    ShortcutButton(QWidget *parent, bool selected) : QToolButton(parent), ink(selected ? "#fff" : "#ccc") {
        setObjectName(selected ? "shortcut" : "hoveredShortcut");
    }

private:
    const QColor ink;
    void paintEvent(QPaintEvent *event) override {
        QToolButton::paintEvent(event);
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        p.translate(10, 10);
        p.setPen(QPen(ink, 1.0));
        p.drawEllipse(QPointF(), 2, 2);
        QPainterPath gear;
        gear.moveTo(-2.25, -4.5);
        for (int i = 0; i < 6; ++i) {
            QTransform rotation;
            rotation.rotate(i * 60);
            for (const auto &pt : {QPointF(-1.5, -4.75), QPointF(-1, -6.5), QPointF(1, -6.5),
                                   QPointF(1.5, -4.75), QPointF(2.75, -4.25)})
                gear.lineTo(rotation.map(pt));
        }
        gear.closeSubpath();
        p.drawPath(gear);
    }
};

class CommandRow final : public PickerRows {
public:
    CommandRow(QListWidget *view, const std::function<void()> &inspect)
        : PickerRows(view, new ShortcutButton(view->parentWidget(), true),
                     new ShortcutButton(view->parentWidget(), false),
                     tr("Configure Keybinding for %1"), tr("Configure Keybinding"), inspect) {}

    QSize sizeHint(const QStyleOptionViewItem &option, const QModelIndex &index) const override {
        if (index.data(Marks).isValid())
            return {100, 22};
        return QStyledItemDelegate::sizeHint(option, index);
    }

    void paint(QPainter *p, const QStyleOptionViewItem &option, const QModelIndex &index) const override {
        const auto keys = index.data(Qt::UserRole).toString();
        // Los saltos usan la presentación de lista habitual.
        if (!index.data(Marks).isValid()) {
            QStyledItemDelegate::paint(p, option, index);
            return;
        }
        QStyleOptionViewItem row(option);
        initStyleOption(&row, index);
        const bool command = index.data(CommandId).isValid();
        if (command)
            row.state.setFlag(QStyle::State_MouseOver, pointed(index));
        const auto text = row.text;
        row.text.clear();
        auto *style = row.widget ? row.widget->style() : QApplication::style();
        style->drawControl(QStyle::CE_ItemViewItem, &row, p, row.widget);
        p->save();
        p->setClipRect(row.rect, Qt::IntersectClip);
        auto font = row.font;
        font.setPixelSize(11);
        p->setFont(font);
        p->setRenderHint(QPainter::Antialiasing);
        const auto metrics = p->fontMetrics();
        const bool action = row.state.testFlag(QStyle::State_Selected) || row.state.testFlag(QStyle::State_MouseOver);
        int x = row.rect.right() - (command && action ? 19 : 0);
        const auto section = index.data(Section).toString();
        if (!section.isEmpty() && index.row() > 0) {
            p->fillRect(row.rect.left() + 4, row.rect.top(), row.rect.width() - 8, 1, QColor("#3c3c3c"));
            row.rect.adjust(0, 1, 0, 0);
        }
        if (!section.isEmpty() && row.rect.width() > 440) {
            const int width = metrics.horizontalAdvance(section);
            x -= width;
            p->setPen(QColor(row.state.testFlag(QStyle::State_Selected) ? "#fff" : "#999"));
            p->drawText(QRect(x - 5, row.rect.top(), width, row.rect.height()), Qt::AlignVCenter, section);
        }
        if (!keys.isEmpty()) {
            x -= drawKeys(nullptr, metrics, keys, 0, 0);
            drawKeys(p, metrics, keys, x, row.rect.top() + 2, 0, row.state);
        }
        const int start = row.rect.left() + 9;
        const auto title = row.fontMetrics.elidedText(text, Qt::ElideRight, std::max(0, x - start - 8));
        QTextLayout layout(title, row.font, p->device());
        layout.setFormats(index.data(Marks).value<QList<QTextLayout::FormatRange>>());
        layout.beginLayout();
        auto line = layout.createLine();
        if (line.isValid())
            line.setLineWidth(std::max(0, x - start - 8));
        layout.endLayout();
        if (line.isValid()) {
            p->setPen(QColor(row.state.testFlag(QStyle::State_Selected) ? "#fff" : "#ccc"));
            line.draw(p, QPointF(start, row.rect.top() + qCeil((row.rect.height() - line.height()) / 2) + 1));
        }
        p->restore();
    }
};
}

QAbstractItemDelegate *commandRenderer(QListWidget *list, const std::function<void()> &inspect) {
    return new CommandRow(list, inspect);
}

QString commandId(QListWidget *list) {
    return list->currentItem() ? list->currentItem()->data(CommandId).toString() : QString();
}

static void highlight(QListWidgetItem *item, const rust::Vec<vrs::FileMark> &ranges) {
    QList<QTextLayout::FormatRange> marks;
    QTextCharFormat emphasis;
    emphasis.setForeground(QColor("#2aaaff"));
    emphasis.setFontWeight(QFont::Bold);
    for (const auto &mark : ranges)
        marks.append({int(mark.start), int(mark.length), emphasis});
    item->setData(Marks, QVariant::fromValue(marks));
}

void addIndentOption(QListWidget *list, const vrs::IndentOption &entry) {
    const auto title = labelOf(entry.title);
    const auto section = labelOf(entry.section);
    auto *item = new QListWidgetItem(title, list);
    highlight(item, entry.marks);
    item->setData(Section, section);
    item->setData(Qt::AccessibleDescriptionRole, section);
    item->setData(Qt::AccessibleTextRole, title);
    if (entry.selected)
        list->setCurrentItem(item);
}

void addCommand(QListWidget *list, const vrs::Keybinding &entry) {
    const auto title = labelOf(entry.title);
    const auto keys = labelOf(entry.keys);
    auto *item = new QListWidgetItem(title, list);
    item->setData(CommandId, labelOf(entry.id));
    item->setData(Qt::UserRole, keys);
    highlight(item, entry.marks);
    item->setData(Recent, entry.recent);
    item->setData(Similar, entry.similar);
    const auto *previous = list->item(list->count() - 2);
    const bool wasRecent = previous && previous->data(Recent).toBool();
    QString section;
    if (entry.similar && previous && !previous->data(Similar).toBool())
        section = QObject::tr("similar commands");
    else if (entry.recent != wasRecent)
        section = entry.recent ? QObject::tr("recently used") : QObject::tr("other commands");
    item->setData(Section, section);
    item->setData(Qt::AccessibleDescriptionRole, section);
    item->setData(Qt::AccessibleTextRole, keys.isEmpty() ? title : title + ", " + keys);
    item->setToolTip(title + "\n" + labelOf(entry.id));
}

Keybindings::Keybindings(QWidget *parent) : QTreeWidget(parent) {
    setObjectName("keybindings");
    setAccessibleName(tr("Métodos abreviados de teclado"));
    setFocusPolicy(Qt::ClickFocus);
    setRootIsDecorated(false);
    setUniformRowHeights(true);
    setAlternatingRowColors(true);
    setHeaderLabels({"Command", "Keybinding", "When", "Source"});
    header()->setSectionResizeMode(QHeaderView::Fixed);
    header()->setDefaultAlignment(Qt::AlignLeft | Qt::AlignVCenter);
    header()->setFixedHeight(31);
#ifdef Q_OS_LINUX
    auto ui = font();
    ui.setFamilies({QStringLiteral("Noto Sans"), ui.family()});
    setFont(ui);
    header()->setFont(ui);
#endif
    setItemDelegateForColumn(1, new Keys(this));
    setStyleSheet(R"(
        #keybindings {background:#1f1f1f;alternate-background-color:#252525;border:none;font-size:13px;}
        #keybindings::item {height:24px;}
        #keybindings::item:selected {color:white;background:#04395e;}
        QHeaderView::section {background:#252525;color:#ccc;font-weight:bold;font-size:13px;border:none;border-bottom:1px solid #1f1f1f;padding-left:4px;}
        QHeaderView::section:first {padding-left:50px;}
        QHeaderView::section:last {padding-left:3px;}
        QScrollBar:vertical {width:9px;margin-top:31px;background:#1f1f1f;}
        QScrollBar::handle:vertical {background:#393939;border-radius:3px;}
    )");
    setItemDelegateForColumn(0, new Title(this));
}

void Keybindings::resizeEvent(QResizeEvent *event) {
    QTreeWidget::resizeEvent(event);
    // Reservar el margen de acciones y el origen. El filtro puede ocultar
    // la barra vertical sin que cambie la posición de las columnas.
    const int available = contentsRect().width();
    constexpr int actionMargin = 46;
    constexpr int source = 113;
    const int command = actionMargin + qRound(available * 0.30);
    const int keys = qRound(available * 0.20);
    setColumnWidth(0, std::max(140, command));
    setColumnWidth(1, std::max(120, keys));
    setColumnWidth(2, std::max(130, available - command - keys - source));
    setColumnWidth(3, 74);
}

void Keybindings::replace(const rust::Vec<vrs::Keybinding> &rows, const QString &query) {
    const int matched = query.size() > 2 && query.startsWith('"') && query.endsWith('"')
        ? (query.contains(' ') ? 2 : 1) : 0;
    // La ventana puede conservar el foco interno sin ser la ventana
    // activa del sistema, por ejemplo al invocar una acción accesible.
    const bool focused = window()->focusWidget() == this;
    clear();
    auto condition = QFontDatabase::systemFont(QFontDatabase::FixedFont);
    condition.setPixelSize(12);
    for (const auto &entry : rows) {
        const auto title = labelOf(entry.title);
        const auto keys = labelOf(entry.keys);
        const auto context = labelOf(entry.context);
        auto *row = new QTreeWidgetItem(this, {title, keys, context, "System"});
        row->setData(0, CommandId, labelOf(entry.id));
        row->setData(1, Qt::UserRole, matched);
        row->setToolTip(0, title + "\n" + labelOf(entry.id));
        row->setToolTip(1, keys);
        row->setToolTip(2, context);
        row->setFont(2, condition);
        row->setForeground(2, QColor("#aaa"));
    }
    // Los botones del filtro no toman el foco de la tabla. Si se estaba
    // copiando una fila, dejar disponible la primera del nuevo resultado.
    if (focused && topLevelItemCount())
        setCurrentItem(topLevelItem(0));
}

void Keybindings::keyPressEvent(QKeyEvent *event) {
    const auto *row = currentItem();
    if (!row || !event->matches(QKeySequence::Copy)) {
        QTreeWidget::keyPressEvent(event);
        return;
    }
    auto keys = row->text(1).toLower();
    keys.replace("⌘", "cmd");
    QJsonObject data{{"key", keys}, {"command", row->data(0, CommandId).toString()}};
    if (!row->text(2).isEmpty())
        data.insert("when", row->text(2));
    QApplication::clipboard()->setText(QString::fromUtf8(QJsonDocument(data).toJson()));
    event->accept();
}
