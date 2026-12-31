#pragma once
#include <algorithm>
#include <cstdint>
#include <limits>

// Guardar la primera fila aunque cambien la fuente o la extensión del índice.
struct EditorScroll {
    int left = 0;
    int row = 0;
    int clipped = 0;
};

// La barra de Qt sólo admite int. Mantener precisión de píxel mientras
// quepa el documento y poder llegar siempre al inicio de la última fila.
class VerticalGrid {
public:
    VerticalGrid(int rows, int height)
        : last(rows - 1), line(height),
          unit(last <= std::numeric_limits<int>::max() / line ? line : 1) {}

    int maximum() const { return last * unit; }
    int singleStep() const { return unit; }
    int pageStep(int pixels) const { return std::max(1, unit == line ? pixels : pixels / line); }
    int first(int value) const { return value / unit; }
    int clipped(int value) const { return value % unit; }
    int position(int row, int inset = 0) const {
        const auto pixels = std::int64_t(row) * line + inset;
        return int(std::clamp<std::int64_t>(unit == line ? pixels : pixels / line, 0, maximum()));
    }

    int reveal(int value, int start, int end, int pixels, bool jump) const {
        const auto top = std::int64_t(start - first(value)) * line - clipped(value);
        const auto span = (std::int64_t(end) - start + 1) * line;
        const int extent = span <= pixels ? int(span) : line;
        if (top >= 0 && top + extent <= pixels)
            return value;
        // Ir a línea coloca el comienzo del renglón en el centro de la vista.
        const int center = jump ? (pixels + 1) / 2 : (pixels - extent) / 2;
        return position(start, -std::clamp(center, 0, std::max(0, pixels - extent)));
    }

private:
    int last;
    int line;
    int unit;
};
