#include "extensions.h"
#include "window.h"
#include "controls.h"
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>

Extensions::Extensions(Window &owner, vrs::Session &session)
    : window(owner), model(session), filter(new QLineEdit(this)),
      empty(new QLabel(tr("No extensions installed."), this)), list(new QListWidget(this)) {
    auto *layout = arrange<QVBoxLayout>(this, 12);
    layout->setSpacing(10);
    auto *heading = new QHBoxLayout;
    heading->addWidget(headingLabel(this, "Extensions"), 1);
    auto *add = tool(this, "+", tr("Importar carpeta de extensión"));
    add->setFocusPolicy(Qt::TabFocus);
    heading->addWidget(add);
    layout->addLayout(heading);
    filter->setObjectName("extensions");
    filter->setAccessibleName(tr("Buscar extensiones instaladas"));
    filter->setPlaceholderText(tr("Search installed extensions"));
    filter->setStyleSheet("QLineEdit {background:#313131;border:1px solid #3c3c3c;padding:5px;}"
                          "QLineEdit:focus {border-color:#0078d4;}");
    filter->installEventFilter(&window);
    layout->addWidget(filter);
    layout->addWidget(new QLabel(tr("⌄  INSTALLED"), this));
    // Esta vista comparte el ancho mínimo con el explorador incluso cuando está oculta.
    empty->setWordWrap(true);
    layout->addWidget(empty);
    layout->addWidget(list, 1);
    list->setObjectName("resources");
    list->setAccessibleName(tr("Temas, fragmentos y avisos"));
    list->setStyleSheet("QListWidget {border:none;} QListWidget::item {padding:5px;}"
                        "QListWidget::item:selected {background:#04395e;}");
    list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    connect(add, &QToolButton::clicked, this, [this] { window.command("vrs.importExtension"); });
    connect(filter, &QLineEdit::textChanged, this, &Extensions::refresh);
    connect(list, &QListWidget::itemClicked, this, [this](QListWidgetItem *item) { apply(list->row(item)); });
    list->installEventFilter(&window);
    list->installEventFilter(this);
}

bool Extensions::eventFilter(QObject *, QEvent *event) {
    if (event->type() != QEvent::KeyPress)
        return false;
    const int key = static_cast<QKeyEvent *>(event)->key();
    if (key != Qt::Key_Return && key != Qt::Key_Enter)
        return false;
    apply(list->currentRow());
    return true;
}

void Extensions::focusFilter() {
    refresh();
    filter->setFocus();
}

void Extensions::sync(const QString &language, uint64_t version) {
    if (isVisible() && (currentLanguage != language || catalog.version != version)) {
        currentLanguage = language;
        refresh();
    }
}

void Extensions::refresh() {
    catalog = model.resources();
    list->clear();
    empty->setVisible(catalog.entries.empty());
    for (const auto &entry : catalog.entries) {
        auto label = labelOf(entry.label);
        if (entry.selected)
            label.prepend("✓ ");
        auto *item = new QListWidgetItem(label, list);
        item->setHidden(!label.contains(filter->text(), Qt::CaseInsensitive));
        item->setToolTip(label.toHtmlEscaped());
        if (entry.kind == vrs::ResourceKind::Notice)
            item->setFlags(Qt::NoItemFlags);
    }
}

void Extensions::apply(int row) {
    if (row < 0 || size_t(row) >= catalog.entries.size())
        return;
    const auto &entry = catalog.entries[size_t(row)];
    if (entry.kind == vrs::ResourceKind::Notice)
        return;
    try {
        window.perform(model.resource(catalog.version, entry.kind, entry.package, entry.index));
    } catch (const std::exception &error) {
        window.report(error);
    }
}
