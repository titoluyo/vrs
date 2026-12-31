#pragma once
#include <QTimer>

class QLineEdit;
class QListWidget;

// El campo conserva el foco mientras las flechas cambian la fila de la lista.
class PickerFeedback final {
public:
    explicit PickerFeedback(QLineEdit *field);
    static QString sideHint();
    void commands(const QListWidget &list);
    void files(const QListWidget &list, bool pending, const QString &removed = {});
    void clear();

private:
    void schedule(const QString &next);
    QLineEdit *query;
    QTimer delay;
    QString message;
    QString hint;
};
