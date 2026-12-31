#pragma once
#include "picker_rows.h"
#include "vrs-qt-bridge/src/lib.rs.h"

class FileRows final : public PickerRows {
public:
    FileRows(QListWidget *list, const std::function<void()> &openBeside,
             const std::function<void(int)> &forget);
    void clear(bool pending = false);
    bool waiting() const;
    void replace(const vrs::Matches &matches, bool keepSelection, bool history);
    QSize sizeHint(const QStyleOptionViewItem &, const QModelIndex &) const override;
    void paint(QPainter *, const QStyleOptionViewItem &, const QModelIndex &) const override;
};
