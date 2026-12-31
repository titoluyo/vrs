//! Resúmenes relativos de un prefijo del documento, en límites de grafema.
use super::{Error, Position, Utf16Position, columns::Columns};
use std::ops::Range;
use unicode_segmentation::UnicodeSegmentation;

const TARGET: usize = 4096;

#[derive(Default, Copy, Clone)]
pub(super) struct Block {
    pub(super) bytes: usize,
    pub(super) units: usize,
    graphemes: usize,
    pub(super) scalars: usize,
    pub(super) columns: Columns,
    pub(super) end: Utf16Position,
}

impl Block {
    fn append(&mut self, other: Self) {
        self.bytes += other.bytes;
        self.units += other.units;
        self.graphemes += other.graphemes;
        self.scalars += other.scalars;
        self.end.line += other.end.line;
        if other.end.line == 0 {
            self.end.character += other.end.character;
            self.columns.append(other.columns);
        } else {
            self.end.character = other.end.character;
            self.columns = other.columns;
        }
    }

    fn push(&mut self, g: &str) {
        let (scalars, units) = if g.len() == 1 {
            (1, 1)
        } else {
            g.chars()
                .fold((0, 0), |(n, u), c| (n + 1, u + c.len_utf16()))
        };
        self.scalars += scalars;
        self.units += units;
        self.bytes += g.len();
        self.graphemes += 1;
        match g {
            "\r" | "\n" | "\r\n" => {
                self.end.line += 1;
                self.end.character = 0;
                self.columns = Columns::default();
            }
            _ => {
                self.end.character += units;
                if g == "\t" {
                    self.columns.tab();
                } else {
                    self.columns.advance(scalars);
                }
            }
        }
    }
}

#[derive(Default)]
pub(super) struct Index {
    blocks: Vec<Block>,
    indexed: usize,
    total_units: Option<usize>,
}

impl Index {
    fn extend(&mut self, text: &str) -> Option<Block> {
        let tail = text.get(self.indexed..)?;
        if tail.is_empty() {
            return None;
        }
        let mut block = Block::default();
        // Mirar un byte más para detectar marcas combinantes en el límite.
        let sample = tail.as_bytes().get(..TARGET + 1).unwrap_or(tail.as_bytes());
        if sample.is_ascii() && !sample.contains(&b'\r') {
            block.bytes = sample.len().min(TARGET);
            block.graphemes = block.bytes;
            block.units = block.bytes;
            block.scalars = block.bytes;
            let mut line_start = 0;
            let mut start = 0;
            for (i, byte) in sample.iter().take(block.bytes).enumerate() {
                match byte {
                    b'\n' => {
                        block.end.line += 1;
                        line_start = i + 1;
                        block.columns = Columns::default();
                        start = i + 1;
                    }
                    b'\t' => {
                        block.columns.advance(i - start);
                        block.columns.tab();
                        start = i + 1;
                    }
                    _ => {}
                }
            }
            block.columns.advance(block.bytes - start);
            block.end.character = block.bytes - line_start;
        } else {
            for g in tail.graphemes(true) {
                block.push(g);
                if block.bytes >= TARGET {
                    break;
                }
            }
        }
        self.blocks.push(block);
        self.indexed += block.bytes;
        Some(block)
    }

    pub fn advance(&mut self, text: &str, blocks: usize) -> usize {
        for _ in 0..blocks {
            if self.extend(text).is_none() {
                break;
            }
        }
        self.indexed
    }

    pub fn known_lines(&self) -> usize {
        1 + self.blocks.iter().map(|b| b.end.line).sum::<usize>()
    }

    pub fn line_start(&mut self, text: &str, row: usize) -> Option<(Position, usize)> {
        let mut prefix = Block::default();
        let mut i = 0;
        while prefix.end.line < row {
            let block = self.blocks.get(i).copied().or_else(|| self.extend(text))?;
            let last = prefix.end.line + block.end.line;
            // Al terminar justo en el salto buscado, el resumen ya contiene
            // los bytes y grafemas del inicio de la siguiente fila.
            if last < row || (last == row && block.end.character == 0) {
                prefix.append(block);
            } else {
                for g in text.get(prefix.bytes..)?.graphemes(true) {
                    prefix.push(g);
                    if prefix.end.line == row {
                        break;
                    }
                }
            }
            i += 1;
        }
        Some((Position(prefix.graphemes), prefix.bytes))
    }

    pub fn position_after(&mut self, text: &str, byte: usize) -> Option<Position> {
        Some(Position(self.prefix_after(text, byte)?.graphemes))
    }

    pub fn indexed_line_at(&mut self, text: &str, byte: usize) -> Option<usize> {
        if byte > self.indexed {
            return None;
        }
        Some(self.prefix_after(text, byte)?.end.line)
    }

    fn prefix_after(&mut self, text: &str, byte: usize) -> Option<Block> {
        if byte > text.len() {
            return None;
        }
        let mut prefix = Block::default();
        let mut i = 0;
        while prefix.bytes < byte {
            let block = self.blocks.get(i).copied().or_else(|| self.extend(text))?;
            if prefix.bytes + block.bytes > byte {
                for g in text.get(prefix.bytes..)?.graphemes(true) {
                    prefix.push(g);
                    if prefix.bytes >= byte {
                        break;
                    }
                }
            } else {
                prefix.append(block);
            }
            i += 1;
        }
        Some(prefix)
    }

    pub fn locate(&mut self, text: &str, at: Position) -> Result<Block, Error> {
        if at.0 > text.len() {
            return Err(Error::InvalidPosition(at));
        }
        let mut prefix = Block::default();
        let mut i = 0;
        while prefix.graphemes < at.0 {
            let block = self
                .blocks
                .get(i)
                .copied()
                .or_else(|| self.extend(text))
                .ok_or(Error::InvalidPosition(at))?;
            if prefix.graphemes + block.graphemes > at.0 {
                let tail = text.get(prefix.bytes..).ok_or(Error::InvalidPosition(at))?;
                for g in tail.graphemes(true).take(at.0 - prefix.graphemes) {
                    prefix.push(g);
                }
                break;
            }
            prefix.append(block);
            i += 1;
        }
        if prefix.graphemes != at.0 {
            return Err(Error::InvalidPosition(at));
        }
        Ok(prefix)
    }

    // Un lector puede pedir la longitud antes de la primera pintura. Contar
    // el sufijo una sola vez sin construir sus grafemas ni alterar el progreso.
    pub fn utf16_len(&mut self, text: &str) -> usize {
        *self.total_units.get_or_insert_with(|| {
            let prefix: usize = self.blocks.iter().map(|b| b.units).sum();
            text.get(self.indexed..).map_or_else(
                || text.encode_utf16().count(),
                |tail| prefix + units_in(tail),
            )
        })
    }

    // El cambio puede empezar dentro de un grafema, por ejemplo un acento
    // añadido a la letra anterior o la eliminación que vuelve a unir CR y LF.
    pub fn units_before(&self, text: &str, byte: usize) -> Option<usize> {
        let mut offset = 0;
        let mut units = 0;
        for block in &self.blocks {
            if offset + block.bytes > byte {
                break;
            }
            offset += block.bytes;
            units += block.units;
        }
        Some(units + units_in(text.get(offset..byte)?))
    }

    pub fn byte_at_utf16(&self, text: &str, mut units: usize) -> Option<usize> {
        if units > text.len() {
            return None;
        }
        let target = units;
        let mut offset = 0;
        for block in &self.blocks {
            if units < block.units {
                break;
            }
            offset += block.bytes;
            units -= block.units;
        }
        if units == 0 {
            return Some(offset);
        }
        // En el sufijo sin indexar, elegir el extremo más próximo cuando
        // una consulta anterior ya calculó la longitud del documento.
        if offset == self.indexed
            && let Some(total) = self.total_units
        {
            let mut remaining = total.checked_sub(target)?;
            if remaining == 0 {
                return Some(text.len());
            }
            if remaining < units {
                for (byte, c) in text.get(offset..)?.char_indices().rev() {
                    remaining = remaining.checked_sub(c.len_utf16())?;
                    if remaining == 0 {
                        return Some(offset + byte);
                    }
                }
                return None;
            }
        }
        Some(offset + Self::prefix_bytes(text.get(offset..)?, units)?)
    }

    fn prefix_bytes(text: &str, mut units: usize) -> Option<usize> {
        if units == 0 {
            return Some(0);
        }
        for (byte, c) in text.char_indices() {
            units = units.checked_sub(c.len_utf16())?;
            if units == 0 {
                return Some(byte + c.len_utf8());
            }
        }
        None
    }

    pub fn utf16_range(&self, text: &str, range: Range<usize>) -> Option<Range<usize>> {
        let count = range.end.checked_sub(range.start)?;
        let from = self.byte_at_utf16(text, range.start)?;
        // Las peticiones de pocas letras y las del sufijo sin índice
        // continúan desde el inicio ya encontrado, sin volver a buscarlo.
        let to = if count <= TARGET || from >= self.indexed {
            from + Self::prefix_bytes(text.get(from..)?, count)?
        } else {
            self.byte_at_utf16(text, range.end)?
        };
        Some(from..to)
    }

    /// El rango pertenece al texto anterior. El texto recibido ya incluye la edición.
    pub fn repair(&mut self, text: &str, old: Range<usize>, inserted: usize) {
        self.total_units = None;
        // Releer el grafema anterior incluso al editar en un límite.
        let mut start = 0;
        let mut first = 0;
        for block in &self.blocks {
            if start + block.bytes >= old.start {
                break;
            }
            start += block.bytes;
            first += 1;
        }
        if first == self.blocks.len() {
            return;
        }
        let Some(tail) = text.get(start..) else {
            *self = Self::default();
            return;
        };
        let mut next = first;
        let mut old_end = start;
        let mut fresh: Vec<Block> = Vec::new();
        let mut current = Block::default();
        let mut end = start;
        let new_end = old.start + inserted;
        for g in tail.graphemes(true) {
            current.push(g);
            end += g.len();
            if end >= new_end {
                let previous = old.end + (end - new_end);
                while old_end < previous
                    && let Some(block) = self.blocks.get(next)
                {
                    old_end += block.bytes;
                    next += 1;
                }
                if next == self.blocks.len() && current.bytes >= TARGET {
                    break;
                }
                // Solo reutilizar el sufijo en un límite común de bloque y
                // grafema. La paridad de banderas puede cambiar muchos límites.
                if old_end == previous && next < self.blocks.len() {
                    if current.bytes >= TARGET / 2 {
                        break;
                    }
                    if let Some(last) = fresh.last_mut() {
                        last.append(std::mem::take(&mut current));
                        break;
                    }
                }
            }
            if current.bytes >= TARGET {
                fresh.push(std::mem::take(&mut current));
            }
        }
        if end == text.len() {
            next = self.blocks.len();
        }
        if current.bytes > 0 {
            fresh.push(current);
        }
        self.indexed = if next == self.blocks.len() {
            end
        } else {
            end + (self.indexed - old_end)
        };
        self.blocks.splice(first..next, fresh);
    }
}

// En UTF-8 válido solo cuenta el byte inicial. Un escalar de cuatro bytes
// aporta dos unidades UTF-16. Los bytes de continuación valen cero aunque
// queden en otro tramo. Sumar 64 aportes de hasta dos cabe en u8 y permite
// vectorizar la lectura sin depender del juego de instrucciones del equipo.
/// Unidades de código UTF-16 de un fragmento UTF-8 sin convertirlo ni copiarlo.
pub fn units_in(text: &str) -> usize {
    text.as_bytes()
        .chunks(64)
        .map(|chunk| {
            let sum: u8 = chunk
                .iter()
                .map(|b| match b {
                    0x80..=0xbf => 0,
                    0xf0..=0xff => 2,
                    _ => 1,
                })
                .sum();
            usize::from(sum)
        })
        .sum()
}
