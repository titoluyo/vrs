#pragma once
#include <QWidget>
#include "vrs-qt-bridge/src/lib.rs.h"

class Window;
class QLineEdit;
class QListWidget;
class QLabel;
class QPushButton;

class Extensions final : public QWidget {
public:
    Extensions(Window &owner, vrs::Session &session);
    void focusFilter();
    void sync(const QString &language, uint64_t version);
private:
    bool eventFilter(QObject *, QEvent *) override;
    void showEvent(QShowEvent *) override;
    void refresh();
    void filterRows();
    bool available(int row) const;
    void apply(int row);
    Window &window;
    vrs::Session &model;
    QLineEdit *filter;
    QPushButton *installed;
    QLabel *count;
    QLabel *empty;
    QListWidget *list;
    vrs::Resources catalog{};
    QString currentLanguage;
    bool refreshPending = true;
};
