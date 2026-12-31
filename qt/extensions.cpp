#include "extensions.h"
#include "window.h"
#include "controls.h"
#include <QKeyEvent>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QPushButton>
#include <QSet>

Extensions::Extensions(Window &owner, vrs::Session &session)
    : window(owner), model(session), filter(new QLineEdit(this)),
      installed(new QPushButton(this)), count(new QLabel(this)),
      empty(new QLabel(this)), list(new QListWidget(this)) {
    auto *layout = arrange<QVBoxLayout>(this);
    layout->setContentsMargins(9, 0, 9, 0);
    auto *header = new QWidget(this);
    header->setFixedHeight(34);
    auto *heading = arrange<QHBoxLayout>(header);
    heading->setContentsMargins(4, 0, 0, 0);
    heading->addWidget(headingLabel(header, "Extensions"), 1);
    auto *add = tool(header, "+", tr("Importar carpeta de extensión"));
    add->setObjectName("importExtension");
    add->setFocusPolicy(Qt::TabFocus);
    heading->addWidget(add);
    layout->addWidget(header);
    layout->addSpacing(3);
    filter->setObjectName("extensions");
    filter->setAccessibleName(tr("Buscar extensiones instaladas"));
    filter->setPlaceholderText(tr("Search installed extensions"));
    filter->setFixedHeight(26);
    filter->setClearButtonEnabled(true);
    filter->setStyleSheet("QLineEdit {background:#313131;border:1px solid #3c3c3c;"
                          "padding:0 6px;border-radius:4px;font-size:13px;}"
                          "QLineEdit:focus {border-color:#0078d4;}");
    filter->installEventFilter(this);
    layout->addWidget(filter);
    layout->addSpacing(11);
    auto *section = new QHBoxLayout;
    installed->setObjectName("installed");
    installed->setAccessibleName(tr("Extensiones instaladas"));
    installed->setFocusPolicy(Qt::TabFocus);
    installed->setCheckable(true);
    installed->setChecked(true);
    installed->setFixedHeight(28);
    installed->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
    installed->setStyleSheet("QPushButton {text-align:left;font-weight:bold;background:transparent;"
                            "border:1px solid transparent;padding-left:4px;}"
                            "QPushButton:hover {background:#2a2d2e;}"
                            "QPushButton:focus {border-color:#0078d4;border-radius:3px;}");
    section->addWidget(installed, 1);
    count->setObjectName("installedCount");
    count->setAlignment(Qt::AlignCenter);
    count->setFixedHeight(18);
    count->setStyleSheet("background:#616161;color:white;border-radius:9px;padding:0 6px;font-size:11px;");
    section->addWidget(count);
    layout->addLayout(section);
    // Esta vista comparte el ancho mínimo con el explorador incluso cuando está oculta.
    empty->setWordWrap(true);
    decorative(empty);
    empty->setObjectName("emptyResources");
    empty->setContentsMargins(4, 6, 4, 6);
    layout->addWidget(empty);
    layout->addWidget(list, 1);
    layout->addStretch();
    list->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Expanding);
    list->setObjectName("resources");
    list->setAccessibleName(tr("Temas, fragmentos y avisos"));
    list->setStyleSheet("QListWidget {border:none;} QListWidget::item {padding:5px;}"
                        "QListWidget::item:selected {background:#04395e;}");
    list->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    connect(add, &QToolButton::clicked, this, [this] { window.command("vrs.importExtension"); });
    connect(filter, &QLineEdit::textChanged, this, &Extensions::filterRows);
    connect(installed, &QPushButton::toggled, this, &Extensions::filterRows);
    connect(list, &QListWidget::itemClicked, this, [this](QListWidgetItem *item) { apply(list->row(item)); });
    list->installEventFilter(this);
    // El último filtro instalado comprueba el foco y resuelve el contexto
    // antes de que la lista o el campo interpreten las teclas locales.
    QWidget *controls[] = {add, filter, installed, list};
    for (auto *control : controls)
        control->installEventFilter(&window);
}

bool Extensions::eventFilter(QObject *source, QEvent *event) {
    if (event->type() != QEvent::KeyPress)
        return false;
    const auto *press = static_cast<QKeyEvent *>(event);
    const int key = press->key();
    if (source == filter) {
        if (key != Qt::Key_Down || press->modifiers() != Qt::NoModifier)
            return false;
        for (int i = 0; i < list->count(); ++i) {
            if (available(i)) {
                list->setCurrentRow(i);
                list->setFocus();
                break;
            }
        }
        return true;
    }
    if (key != Qt::Key_Return && key != Qt::Key_Enter)
        return false;
    if (!press->isAutoRepeat() &&
        (press->modifiers() == Qt::NoModifier || press->modifiers() == Qt::KeypadModifier))
        apply(list->currentRow());
    return true;
}

void Extensions::focusFilter() {
    filter->setFocus();
}

void Extensions::showEvent(QShowEvent *event) {
    QWidget::showEvent(event);
    // Ctrl+B también puede mostrar la lista después de cambiar de archivo.
    if (refreshPending)
        refresh();
}

void Extensions::sync(const QString &language, uint64_t version) {
    if (currentLanguage == language && catalog.version == version)
        return;
    currentLanguage = language;
    if (isVisible())
        refresh();
    else
        refreshPending = true;
}

void Extensions::refresh() {
    catalog = model.resources();
    refreshPending = false;
    list->clear();
    QSet<size_t> packages;
    for (const auto &entry : catalog.entries) {
        if (entry.kind != vrs::ResourceKind::DefaultTheme)
            packages.insert(entry.package);
        auto label = labelOf(entry.label);
        if (entry.selected)
            label.prepend("✓ ");
        auto *item = new QListWidgetItem(label, list);
        item->setToolTip(label.toHtmlEscaped());
        if (entry.kind == vrs::ResourceKind::Notice)
            item->setFlags(Qt::NoItemFlags);
    }
    count->setText(QString::number(packages.size()));
    installed->setAccessibleDescription(tr("Total de extensiones instaladas · %1").arg(count->text()));
    filterRows();
}

void Extensions::filterRows() {
    const bool expanded = installed->isChecked();
    installed->setText(expanded ? tr("⌄  Installed") : tr("›  Installed"));
    const auto query = filter->text();
    bool matches = false;
    for (int i = 0; i < list->count(); ++i) {
        auto *item = list->item(i);
        const bool hidden = !item->text().contains(query, Qt::CaseInsensitive);
        if (item->isHidden() != hidden)
            item->setHidden(hidden);
        matches |= !hidden;
    }
    if (!expanded || (list->currentItem() && list->currentItem()->isHidden()))
        list->setCurrentRow(-1);
    empty->setText(list->count() ? tr("No matching resources.") : tr("No extensions installed."));
    empty->setVisible(expanded && !matches);
    list->setVisible(expanded && matches);
}

bool Extensions::available(int row) const {
    auto *item = list->item(row);
    return list->isVisible() && item && !item->isHidden() && (item->flags() & Qt::ItemIsEnabled);
}

void Extensions::apply(int row) {
    if (!available(row) || size_t(row) >= catalog.entries.size())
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
