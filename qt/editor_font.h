#pragma once
#include <QFontDatabase>
#include <QFontInfo>

inline QFont editorFont() {
    auto font = QFontDatabase::systemFont(QFontDatabase::FixedFont);
#ifdef Q_OS_WIN
    // En Windows la variante bitmap de Noto Color Emoji puede dar avance
    // cero. Preferir la fuente del sistema y una alternativa de contorno.
    font.setFamilies({QFontInfo(font).family(), "Segoe UI Emoji", "Noto Sans Symbols2", "Noto Color Emoji"});
#else
    font.setFamilies({QFontInfo(font).family(), "Noto Color Emoji", "Segoe UI Emoji", "Apple Color Emoji"});
#endif
    font.setPixelSize(14);
    return font;
}
