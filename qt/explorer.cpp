#include "explorer.h"
#include "controls.h"
#include "window.h"
#include <QAbstractListModel>
#include <QLabel>
#include <QListView>
#include <QStyledItemDelegate>
#include <QStyleOptionToolButton>
#include <QPainter>
#include <QKeyEvent>

// La expansión y la ordenación las resuelve Project en Rust.
class Rows final : public QAbstractListModel {
public:
    using QAbstractListModel::QAbstractListModel;
    void replace(vrs::Tree tree) {
        beginResetModel();
        snapshot = std::move(tree);
        endResetModel();
    }
    int rowCount(const QModelIndex &parent = {}) const override {
        return parent.isValid() ? 0 : int(snapshot.nodes.size());
    }
    QVariant data(const QModelIndex &index, int role) const override {
        if (!index.isValid() || index.row() >= rowCount())
            return {};
        const auto &entry = snapshot.nodes[size_t(index.row())];
        switch (role) {
        case Qt::DisplayRole: return labelOf(entry.name);
        case Qt::UserRole: return int(entry.depth);
        case Qt::UserRole + 1: return entry.directory;
        case Qt::UserRole + 2: return entry.expanded;
        default: return {};
        }
    }
    uint64_t generation() const { return snapshot.generation; }
    QString root() const { return labelOf(snapshot.root); }

private:
    vrs::Tree snapshot{};
};

namespace {
// El tamaño del proyecto no debe imponer el ancho mínimo del explorador.
// Acortar solo el dibujo conserva el nombre completo para el lector.
class ProjectButton final : public QToolButton {
public:
    using QToolButton::QToolButton;

private:
    void initStyleOption(QStyleOptionToolButton *option) const override {
        QToolButton::initStyleOption(option);
        option->text = option->fontMetrics.elidedText(text(), Qt::ElideRight, width() - 8);
        option->text.replace("&", "&&");
    }
};

class EntryPainter final : public QStyledItemDelegate {
public:
    using QStyledItemDelegate::QStyledItemDelegate;
    QSize sizeHint(const QStyleOptionViewItem &, const QModelIndex &) const override {
        return {100, 22};
    }
    void paint(QPainter *p, const QStyleOptionViewItem &option, const QModelIndex &idx) const override {
        p->save();
        const auto box = option.rect;
        const auto depth = idx.data(Qt::UserRole).toInt();
        const auto x = box.left() + 16 + depth * 8;
        const auto y = box.center().y();
        const bool selected = option.state.testFlag(QStyle::State_Selected);
        const bool focused = option.state.testFlag(QStyle::State_HasFocus);
        const bool active = selected && option.widget && option.widget->hasFocus();
        if (focused || selected || option.state.testFlag(QStyle::State_MouseOver)) {
            p->setPen(Qt::NoPen);
            if (focused)
                p->setPen(QColor("#0078d4"));
            if (selected)
                p->setBrush(QColor(active ? "#04395e" : "#37373d"));
            else if (focused)
                p->setBrush(Qt::NoBrush);
            else
                p->setBrush(QColor("#2b2b2b"));
            p->drawRoundedRect(focused ? box.adjusted(0, 0, -1, -1) : box, 3, 3);
        }
        if (depth) {
            p->setPen(QColor("#464646"));
            p->drawLine(x - 8, box.top(), x - 8, box.bottom());
        }
        p->setPen(QColor(active ? "#fff" : "#ccc"));
        if (idx.data(Qt::UserRole + 1).toBool()) {
            p->setRenderHint(QPainter::Antialiasing);
            p->save();
            p->translate(x + 4, y + 1);
            if (idx.data(Qt::UserRole + 2).toBool())
                p->rotate(90);
            p->drawPolyline(QPolygon({QPoint(-2, -4), QPoint(2, 0), QPoint(-2, 4)}));
            p->restore();
        } else {
            for (int i = 0; i < 4; ++i)
                p->drawLine(x, y - 3 + i * 2, x + 7 - 3 * (i % 2), y - 3 + i * 2);
        }
        p->drawText(box.adjusted(x + 14, 0, 0, 0), Qt::AlignVCenter, idx.data().toString());
        p->restore();
    }
};
}

Explorer::Explorer(Window &window)
    : owner(window), rows(new Rows(this)), list(new QListView(this)), project(new ProjectButton(this)) {
    setObjectName("explorer");
    auto *layout = arrange<QVBoxLayout>(this);
    layout->setContentsMargins(5, 0, 5, 0);
    auto *header = new QWidget(this);
    header->setFixedHeight(34);
    auto *bar = arrange<QHBoxLayout>(header);
    bar->setContentsMargins(8, 0, 0, 0);
    bar->addWidget(headingLabel(header, "Explorer"), 1);
    auto *refresh = tool(header, "↻", tr("Actualizar"));
    bar->addWidget(refresh);
    layout->addWidget(header);
    project->setFixedHeight(27);
    project->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
    project->setStyleSheet("QToolButton {text-align:left; font-weight:bold;}"
                          "QToolButton:focus {border:1px solid #0078d4; border-radius:3px;}");
    project->setObjectName("projectHeader");
    project->setFocusPolicy(Qt::NoFocus);
    project->installEventFilter(&window);
    layout->addWidget(project, 0, Qt::AlignLeft);
    list->setObjectName("files");
    list->setAccessibleName(tr("Archivos del proyecto"));
    list->setUniformItemSizes(true);
    list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    list->setModel(rows);
    list->setItemDelegate(new EntryPainter(list));
    list->setFrameShape(QFrame::NoFrame);
    layout->addWidget(list, 1);
    space = new QWidget(this);
    space->hide();
    layout->addWidget(space, 1);
    for (auto label : {"Outline", "Timeline"}) {
        auto *section = new QLabel(QStringLiteral("›   ") + label, this);
        decorative(section);
        section->setFixedHeight(28);
        section->setStyleSheet("border-top:1px solid #2b2b2b; padding-left:12px; font-weight:bold;");
        section->setToolTip(tr("Vista pendiente de integración"));
        layout->addWidget(section);
    }
    connect(refresh, &QToolButton::clicked, &window, &Window::reload);
    connect(project, &QToolButton::clicked, this, [this, &window] {
        if (root().isEmpty()) {
            window.command("workbench.action.files.openFolder");
            return;
        }
        list->setHidden(!list->isHidden());
        space->setVisible(list->isHidden());
        project->setText((list->isHidden() ? "  ›  " : "  ⌄  ") + root());
        focusTree();
    });
    list->installEventFilter(this);
    list->installEventFilter(&window);
    connect(list, &QListView::clicked, this, [this](const QModelIndex &index) {
        activate(index, false);
    });
    connect(list, &QListView::doubleClicked, this, [this](const QModelIndex &index) {
        if (!index.data(Qt::UserRole + 1).toBool())
            activate(index, true);
    });
    reset({});
}

void Explorer::focusTree() {
    if (list->isHidden() || root().isEmpty())
        project->setFocus();
    else
        list->setFocus();
}

void Explorer::activate(const QModelIndex &index, bool permanent) {
    if (!index.isValid())
        return;
    const int row = index.row();
    owner.explore(rows->generation(), size_t(row), permanent);
    if (!permanent) {
        // Plegar cambia la generación. La carpeta conserva su propia fila.
        list->setCurrentIndex(rows->index(row));
        list->setFocus();
    }
}

bool Explorer::eventFilter(QObject *object, QEvent *event) {
    if (object != list || event->type() != QEvent::KeyPress)
        return false;
    const auto *key = static_cast<QKeyEvent *>(event);
    if (key->modifiers() & ~Qt::KeypadModifier)
        return false;
    const auto index = list->currentIndex();
    if (!index.isValid())
        return false;
    const auto dir = index.data(Qt::UserRole + 1).toBool();
    const auto expanded = index.data(Qt::UserRole + 2).toBool();
    const int depth = index.data(Qt::UserRole).toInt();
    const int row = index.row();
    // El marco de foco sigue las flechas. La selección cambia al abrir.
    auto focusRow = [this](int target) {
        const auto next = rows->index(target);
        if (next.isValid()) {
            list->selectionModel()->setCurrentIndex(next, QItemSelectionModel::NoUpdate);
            list->scrollTo(next);
        }
    };
    switch (key->key()) {
    case Qt::Key_Up:
    case Qt::Key_Down:
        focusRow(row + (key->key() == Qt::Key_Up ? -1 : 1));
        return true;
    case Qt::Key_Enter:
    case Qt::Key_Return:
        activate(index, !dir);
        return true;
    case Qt::Key_Right:
        if (dir && !expanded) {
            activate(index, false);
        } else if (dir && rows->index(row + 1).data(Qt::UserRole).toInt() > depth) {
            focusRow(row + 1);
        }
        return true;
    case Qt::Key_Left:
        if (expanded) {
            activate(index, false);
        } else if (depth) {
            for (int i = row - 1; i >= 0; --i) {
                const auto previous = rows->index(i);
                if (previous.data(Qt::UserRole).toInt() < depth) {
                    focusRow(i);
                    break;
                }
            }
        }
        return true;
    default:
        return false;
    }
}

void Explorer::reset(vrs::Tree tree) {
    rows->replace(std::move(tree));
    space->hide();
    list->show();
    project->setAccessibleName(root());
    project->setToolTip(root().isEmpty() ? QString() : "<qt>" + root().toHtmlEscaped() + "</qt>");
    project->setText(root().isEmpty() ? tr("Open Folder…") : "  ⌄  " + root());
}

QString Explorer::root() const { return rows->root(); }

void Explorer::sync(vrs::Session &session) {
    const auto focus = session.tree_focus();
    if (focus.generation != rows->generation())
        rows->replace(session.tree());
    const auto index = focus.selected ? rows->index(int(focus.row)) : QModelIndex();
    if (index != list->currentIndex() || (index.isValid() && !list->selectionModel()->isSelected(index))) {
        list->selectionModel()->setCurrentIndex(index, QItemSelectionModel::ClearAndSelect);
        if (index.isValid())
            list->scrollTo(index);
    }
}
