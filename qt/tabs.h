#pragma once
#include <QHash>
#include <QPointer>
#include <QSet>
#include <QVariant>
#include <QTabBar>

class TabItem;

class Tabs final : public QTabBar {
public:
    static void installAccessibility();
    Tabs(QWidget *parent, size_t group);
    QSize tabSizeHint(int i) const override;
    QSize minimumTabSizeHint(int i) const override { return tabSizeHint(i); }
    void paintEvent(QPaintEvent *) override;

    QRect tabArea() const;
    QWidget *scrollButtonAt(QPoint point) const;
    bool pointsAt(const QWidget *close) const;
    void setLabel(int index, const QString &name, const QString &detail);
    QString label(int index) const;
    QString editorName(int index) const;
    void bind(int index, qulonglong token);
    void retain(const QSet<qulonglong> &open);
    QObject *item(int index) const;

protected:
    bool event(QEvent *event) override;
    void mousePressEvent(QMouseEvent *event) override;
    void mouseDoubleClickEvent(QMouseEvent *event) override;
    void mouseReleaseEvent(QMouseEvent *event) override;

private:
    const size_t group;
    QList<QPointer<QWidget>> scrollButtons;
    int visibleTabAt(QPoint point) const;
    QPoint hoverPosition{-1, -1};
    QVariant closingToken;
    QHash<qulonglong, TabItem *> items;
    TabItem *retired = nullptr;
};
