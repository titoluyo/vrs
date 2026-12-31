#pragma once
#include <QWidget>
#include "vrs-qt-bridge/src/lib.rs.h"

class Window;
class QLineEdit;
class QListWidget;
class QLabel;

class Extensions final : public QWidget {
public:
    Extensions(Window &owner, vrs::Session &session);
    void focusFilter();
    void sync(const QString &language, uint64_t version);
private:
    bool eventFilter(QObject *, QEvent *) override;
    void refresh();
    void apply(int row);
    Window &window;
    vrs::Session &model;
    QLineEdit *filter;
    QLabel *empty;
    QListWidget *list;
    vrs::Resources catalog{};
    QString currentLanguage;
};
