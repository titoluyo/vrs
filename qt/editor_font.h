#pragma once
#include <QFontDatabase>
#include <QFontInfo>
#include <QStringList>

inline QFont editorFont() {
    auto font = QFontDatabase::systemFont(QFontDatabase::FixedFont);
#ifdef Q_OS_WIN
    // La fuente fija solicitada puede haberse sustituido por una proporcional.
    // Comprobar la familia efectiva antes de aceptar otra sustitución.
    if (!QFontInfo(font).fixedPitch()) {
        for (const auto *family : {"Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono"}) {
            const QFont candidate(QString::fromLatin1(family));
            if (QFontInfo(candidate).fixedPitch()) {
                font = candidate;
                break;
            }
        }
    }
    // En Windows la variante bitmap de Noto Color Emoji puede dar avance
    // cero. Preferir la fuente del sistema y una alternativa de contorno.
    font.setFamilies({QFontInfo(font).family(), "Segoe UI Emoji", "Noto Sans Symbols2", "Noto Color Emoji"});
#else
    font.setFamilies({QFontInfo(font).family(), "Noto Color Emoji", "Segoe UI Emoji", "Apple Color Emoji"});
#endif
    font.setPixelSize(14);
    return font;
}
