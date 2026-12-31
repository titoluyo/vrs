#pragma once
#include <QString>
#include <cstdio>

#define CHECK_READER(test) do { if (!(test)) { std::fprintf(stderr, "Fallo en %d: %s\n", __LINE__, #test); return 1; } } while (false)

struct ReaderSample {
    QString file;
    QString text;
    QString selection;

    // Ejercitar en todos los sistemas la separación de acentos que se observó en macOS.
    QString diskName() const { return file.normalized(QString::NormalizationForm_D); }
    bool matchesName(const QString &name) const {
        return name.normalized(QString::NormalizationForm_C)
            == QStringLiteral("Editor de texto %1, grupo 0").arg(file);
    }
    int start() const { return int(text.indexOf(selection)); }
    int end() const { return start() + int(selection.size()); }
};

inline ReaderSample sampleFor(bool second) {
    if (second)
        return {QStringLiteral("otro.txt"), QStringLiteral("a🌍\r\n東京\r\n"), QStringLiteral("東京")};
    return {QStringLiteral("edición 東京.txt"), QStringLiteral("uno e\u0301 🌍\r\ndos"), QStringLiteral("e\u0301 🌍")};
}

#if defined(Q_OS_MACOS)
int readCocoa(quintptr handle, const ReaderSample &sample);
#elif defined(Q_OS_WIN)
int readWindows(quintptr handle, const ReaderSample &sample);
#endif
