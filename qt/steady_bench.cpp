// Laboratorio. El lanzador genera un archivo temporal y mide desde otro proceso.
#include "editor.h"
#include "index_latency.h"
#include "process_usage.h"
#include "window.h"
#include <QAccessible>
#include <QCryptographicHash>
#include <QFile>
#include <QJsonDocument>
#include <QKeyEvent>
#include <QSysInfo>
#include <QTimer>
#include <QWindow>
#include <algorithm>
#include <cstdio>

namespace {
bool announce(const char *message) {
    return std::puts(message) >= 0 && std::fflush(stdout) == 0;
}

// Primer par al abrir, diez pares con el índice completo y, si hay
// suficientes filas, diez desplazamientos de ida y vuelta.
constexpr int editCount = 22;
constexpr int pageCount = 20;

bool sendStep(IndexProbe &app, Editor &pane, int step, qint64 indexed, bool forward) {
    const bool page = step >= editCount;
    const bool back = step % 2 && !(page && forward);
    const auto key = page ? (back ? Qt::Key_PageUp : Qt::Key_PageDown)
                          : (back ? Qt::Key_Z : Qt::Key_X);
    QKeyEvent event(QEvent::KeyPress, key, back && !page ? Qt::ControlModifier : Qt::NoModifier,
                    !page && !back ? QStringLiteral("x") : QString());
    app.send(pane.viewport(), &pane, &event, indexed);
    const auto cursor = pane.cursor();
    if (page)
        return back ? cursor.row == 0 && pane.scrollPosition().row == 0
                    : cursor.row > 0 && pane.scrollPosition().row > 0;
    return cursor.row == 0 && cursor.column == (back ? 0u : 1u);
}
}

int main(int argc, char **argv) {
    IndexProbe app(argc, argv);
    auto args = app.arguments();
    const bool isolated = args.value(1) == "--isolated";
    if (isolated)
        args.removeAt(1);
    const bool forward = args.value(1) == "--forward";
    if (forward)
        args.removeAt(1);
    if (args.size() != 2 && args.size() != 3)
        return 2;
    const auto receipt = args[1] + ".done";
    if (QFile::exists(receipt))
        return 2;
    Window window;
    if (!window.openFile(args[1]) || (args.size() == 3 && !window.importExtension(args[2])))
        return 1;
    const auto bytes = window.progress().bytes;
    auto *pane = window.editorAt(0);
    // Fijar el área del cliente en pantallas pequeñas de CI para ambos temas.
    const bool compact = qEnvironmentVariableIsSet("VRS_STEADY_COMPACT");
    if (compact)
        window.setFixedSize(960, 640);
    window.show();
    int step = 0;
    int pageRows = 0;
    int pages = 0;
    QJsonArray positions;
    bool idle = false;
    bool firstReported = false;
    QElapsedTimer clock;
    clock.start();
    qint64 next = 0;
    QTimer receiptTimer;
    QObject::connect(&receiptTimer, &QTimer::timeout, &app, [&] {
        if (QFile::exists(receipt)) {
            idle = true;
            app.exit(0);
        } else if (clock.elapsed() > 60000) {
            app.exit(1);
        }
    });
    QJsonObject usage;
    const auto ready = [&] {
        if (!announce("idle")) {
            app.exit(1);
            return;
        }
        // Con muestreo externo, esperar antes de consultar la señal del lanzador.
        QTimer::singleShot(isolated ? 0 : 1500, &app, [&] { receiptTimer.start(200); });
    };
    const auto measureIdle = [&] {
        if (!isolated) {
            ready();
            return;
        }
        const auto before = ProcessUsage::read();
        if (!before) {
            app.exit(1);
            return;
        }
        const auto start = clock.nsecsElapsed();
        QTimer::singleShot(1000, Qt::PreciseTimer, &app, [&, start, before] {
            const auto after = ProcessUsage::read();
            if (!after || after->cpuUs < before->cpuUs || after->peakKiB <= 0) {
                app.exit(1);
                return;
            }
            usage = QJsonObject{{"cpu_us", after->cpuUs - before->cpuUs},
                                {"elapsed_ns", clock.nsecsElapsed() - start},
                                {"peak_kib", after->peakKiB}};
            ready();
        });
    };
    QTimer poll;
    poll.setTimerType(Qt::PreciseTimer);
    QObject::connect(&poll, &QTimer::timeout, &app, [&] {
        const auto state = window.progress();
        const auto now = clock.elapsed();
        if (now > 45000 || !app.valid() || window.editorAt(0) != pane
            || state.bytes != bytes + (step < editCount ? step % 2 : 0)) {
            app.exit(1);
            return;
        }
        if (compact && window.size() != QSize(960, 640)) {
            app.exit(1);
            return;
        }
        if (!window.windowHandle()->isExposed() || app.pending())
            return;
        if (step == 1 && !firstReported) {
            if (!announce("first"))
                app.exit(1);
            firstReported = true;
        }
        if (step >= 2 && state.indexed != state.bytes)
            return;
        if (step == editCount) {
            pages = state.lines > 40 ? pageCount : 0;
            if (forward) {
                // Dejar espacio para una pantalla completa después del último avance.
                pageRows = pane->pageSize();
                const auto whole = state.lines > 0 ? (state.lines - 1) / size_t(pageRows) : 0;
                if (whole < 2) {
                    app.exit(1);
                    return;
                }
                pages = int(std::min<size_t>(whole - 1, pageCount));
            }
        }
        if (now < next && step != editCount + pages)
            return;
        if (forward && step > editCount) {
            const auto row = pane->scrollPosition().row;
            const auto cursor = pane->cursor();
            if (pane->pageSize() != pageRows || cursor.row != size_t(step - editCount) * size_t(pageRows)
                || cursor.column != 0 || (!positions.isEmpty() && row <= positions.last().toInt())) {
                app.exit(1);
                return;
            }
            positions.append(row);
        }
        if (step == editCount + pages) {
            poll.stop();
            QTimer::singleShot(400, &app, measureIdle);
            return;
        }
        if (!sendStep(app, *pane, step, qint64(state.indexed), forward)) {
            app.exit(1);
            return;
        }
        ++step;
        next = now + 40;
    });
    poll.start(5);
    if (app.exec() || !idle || app.samples().size() != step || window.editorAt(0) != pane)
        return 1;

    // La comprobación final puede copiar el documento. Hacerla fuera del muestreo de RSS.
    auto *node = QAccessible::queryAccessibleInterface(pane);
    if (!node || !node->textInterface())
        return 1;
    const auto content = node->textInterface()->text(0, -1).toUtf8();
    const auto hash = QCryptographicHash::hash(content, QCryptographicHash::Sha256).toHex();
    QJsonObject result{
        {"aurora", args.size() == 3}, {"qpa", app.platformName()}, {"qt", qVersion()},
        {"arch", QSysInfo::buildCpuArchitecture()},
        {"scale", window.devicePixelRatioF()}, {"width", window.width()}, {"height", window.height()},
        {"document", QString::fromLatin1(hash)}, {"samples", app.samples()}
    };
    if (forward) {
        result.insert("page_rows", pageRows);
        result.insert("first_rows", positions);
    }
    if (isolated)
        result.insert("process", usage);
    if (!window.close())
        return 1;
    return announce(QJsonDocument(result).toJson(QJsonDocument::Compact).constData()) ? 0 : 1;
}
