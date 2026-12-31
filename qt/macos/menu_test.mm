// Únicamente para CTest. Consultar el menú de AppKit, no la lista de QAction.
#import <AppKit/AppKit.h>
#include "window.h"
#include "editor.h"
#include <QApplication>
#include <QElapsedTimer>
#include <QMenuBar>
#include <QMessageBox>
#include <QTemporaryFile>
#include <QThread>
#include <QTimer>
#include <QToolButton>
#include <cstdio>

#define CHECK(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

namespace {
template<class Predicate>
bool waitFor(Predicate ready) {
    QElapsedTimer elapsed;
    elapsed.start();
    while (!ready() && elapsed.elapsed() < 4000) {
        QApplication::processEvents();
        QThread::msleep(10);
    }
    return ready();
}

NSMenuItem *splitItem() {
    for (NSMenuItem *entry in NSApp.mainMenu.itemArray) {
        NSMenuItem *item = [entry.submenu itemWithTitle:@"Split Editor"];
        if (item && !item.hidden && item.enabled)
            return item;
    }
    return nil;
}

int split(Window &window, int width) {
    auto *bar = qobject_cast<QMenuBar *>(window.menuWidget());
    CHECK(bar && bar->isNativeMenuBar());
    window.resize(width, 600);
    window.show();
    window.raise();
    window.activateWindow();
    CHECK(waitFor([&] { return window.isActiveWindow() && splitItem(); }));
    CHECK(!window.findChild<QToolButton *>("compactMenu"));
    CHECK(window.groupCount() == 1);
    auto *item = splitItem();
    auto *menu = item.menu;
    [menu performActionForItemAtIndex:[menu indexOfItem:item]];
    CHECK(waitFor([&] { return window.groupCount() == 2; }));
    return 0;
}

int cancelQuit(Window &window) {
    CHECK(NSApp.mainMenu.numberOfItems > 0);
    auto *appMenu = [NSApp.mainMenu itemAtIndex:0].submenu;
    NSMenuItem *quit = nil;
    for (NSMenuItem *item in appMenu.itemArray) {
        if ([item.keyEquivalent isEqualToString:@"q"] &&
            item.keyEquivalentModifierMask == NSEventModifierFlagCommand && !item.hidden) {
            CHECK(!quit);
            quit = item;
        }
    }
    CHECK(quit && quit.enabled);
    auto *view = window.editorAt(1);
    window.commit(view->token(), QStringLiteral("é"));
    CHECK(window.progress().bytes == 7);
    bool asked = false;
    QTimer cancel;
    QObject::connect(&cancel, &QTimer::timeout, &window, [&] {
        if (auto *box = qobject_cast<QMessageBox *>(QApplication::activeModalWidget())) {
            asked = box->parentWidget() == &window;
            box->reject();
        }
    });
    cancel.start(10);
    [appMenu performActionForItemAtIndex:[appMenu indexOfItem:quit]];
    CHECK(waitFor([&] { return asked; }));
    cancel.stop();
    CHECK(window.isVisible() && window.progress().bytes == 7 && window.editorAt(1) == view);
    window.command("undo");
    CHECK(window.progress().bytes == 5);
    return 0;
}

int exercise() {
    QTemporaryFile file;
    CHECK(file.open() && file.write("texto") == 5);
    file.close();
    Window first, second;
    CHECK(first.openFile(file.fileName()) && second.openFile(file.fileName()));
    CHECK(split(first, 820) == 0);
    CHECK(second.groupCount() == 1);
    CHECK(split(second, 1280) == 0);
    CHECK(first.groupCount() == 2 && second.groupCount() == 2);
    CHECK(cancelQuit(second) == 0);
    CHECK(first.isVisible() && first.progress().bytes == 5);
    CHECK(second.close() && first.close());
    return 0;
}
}

int main(int argc, char **argv) {
    QApplication::setAttribute(Qt::AA_DontUseNativeDialogs);
    QApplication app(argc, argv);
    CHECK(app.platformName() == "cocoa");
    app.setQuitOnLastWindowClosed(false);
    int result = 1;
    QTimer::singleShot(0, &app, [&] {
        result = exercise();
        app.quit();
    });
    app.exec();
    return result;
}
