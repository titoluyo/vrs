#pragma once

#include <QtGlobal>
#include <optional>
#ifdef Q_OS_WIN
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#ifdef Q_OS_LINUX
#include <QFile>
#endif
#endif

// Solo el proceso de la sonda. Los contadores acumulados permiten observar
// el reposo y el máximo residente sin interrumpir edición ni pintura.
struct ProcessUsage {
    qint64 cpuUs;
    qint64 peakKiB;

    static std::optional<ProcessUsage> read() {
#ifdef Q_OS_WIN
        const auto process = GetCurrentProcess();
        FILETIME created{}, exited{}, kernel{}, user{};
        PROCESS_MEMORY_COUNTERS memory{};
        if (!GetProcessTimes(process, &created, &exited, &kernel, &user)
            || !GetProcessMemoryInfo(process, &memory, sizeof(memory)))
            return std::nullopt;
        const auto ticks = [](FILETIME time) {
            return (quint64(time.dwHighDateTime) << 32) | time.dwLowDateTime;
        };
        return ProcessUsage{qint64((ticks(kernel) + ticks(user)) / 10),
                            qint64(memory.PeakWorkingSetSize / 1024)};
#else
        rusage usage{};
        if (getrusage(RUSAGE_SELF, &usage) != 0)
            return std::nullopt;
        const auto micros = [](timeval time) {
            return qint64(time.tv_sec) * 1000000 + time.tv_usec;
        };
        const auto cpu = micros(usage.ru_utime) + micros(usage.ru_stime);
#ifdef Q_OS_LINUX
        // ru_maxrss puede incluir la memoria del lanzador antes de exec.
        // VmHWM corresponde al espacio de memoria del ejecutable actual.
        QFile status(QStringLiteral("/proc/self/status"));
        if (!status.open(QIODevice::ReadOnly))
            return std::nullopt;
        for (const auto &line : status.readAll().split('\n')) {
            if (line.startsWith("VmHWM:")) {
                const auto fields = line.simplified().split(' ');
                if (fields.size() == 3 && fields[2] == "kB")
                    return ProcessUsage{cpu, fields[1].toLongLong()};
            }
        }
        return std::nullopt;
#elif defined(Q_OS_MACOS)
        return ProcessUsage{cpu, usage.ru_maxrss / 1024};
#else
        return std::nullopt;
#endif
#endif
    }
};
