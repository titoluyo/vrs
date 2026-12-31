#pragma once
#include <QJsonObject>
#ifdef Q_OS_LINUX
#include <sys/resource.h>
#include <time.h>
#endif

// Solo para index-bench. Muestrear en el hilo de Qt. Los relojes de
// usuario y sistema de getrusage pueden avanzar a saltos de varios ms.
class IndexThread {
public:
    void start() {
#ifdef Q_OS_LINUX
        available = getrusage(RUSAGE_THREAD, &initial) == 0 &&
                    clock_gettime(CLOCK_THREAD_CPUTIME_ID, &begin) == 0;
#endif
    }

    void finish(QJsonObject &sample) const {
#ifdef Q_OS_LINUX
        timespec end{};
        rusage last{};
        if (!available || clock_gettime(CLOCK_THREAD_CPUTIME_ID, &end) != 0 ||
            getrusage(RUSAGE_THREAD, &last) != 0)
            return;
        sample.insert("thread_ns", qint64(end.tv_sec - begin.tv_sec) * 1000000000 +
                                   end.tv_nsec - begin.tv_nsec);
        sample.insert("voluntary", qint64(last.ru_nvcsw - initial.ru_nvcsw));
        sample.insert("involuntary", qint64(last.ru_nivcsw - initial.ru_nivcsw));
#else
        Q_UNUSED(sample);
#endif
    }

private:
#ifdef Q_OS_LINUX
    timespec begin{};
    rusage initial{};
    bool available = false;
#endif
};
