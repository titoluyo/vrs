//! Límites por grafema en la dirección del gesto. El índice puede estar incompleto.
use crate::{Command, Editor, Error, Position, Selection};
use unicode_segmentation::UnicodeSegmentation;

// En un límite de inserción se prefiere la palabra al separador
// y el separador al espacio. Un salto nunca pertenece a una palabra.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum Kind {
    Line,
    Space,
    Separator,
    Word,
}

fn classify(grapheme: &str) -> Kind {
    match grapheme {
        "\n" | "\r" | "\r\n" => Kind::Line,
        " " | "\t" => Kind::Space,
        _ if r#"`~!@#$%^&*()-=+[{]}\|;:'",.<>/?"#.contains(grapheme) => Kind::Separator,
        _ => Kind::Word,
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum Gesture {
    MoveLeft,
    MoveRight,
    DeleteLeft,
    DeleteRight,
}

fn distance(parts: impl Iterator<Item = Kind>, gesture: Gesture) -> usize {
    use Gesture::*;
    use Kind::*;
    let mut parts = parts.peekable();
    let deleting = matches!(gesture, DeleteLeft | DeleteRight);
    let mut count = usize::from(parts.next_if_eq(&Line).is_some());
    if count > 0 && deleting {
        return count;
    }
    while parts.next_if_eq(&Space).is_some() {
        count += 1;
    }
    // Supr consume solo los blancos. Retroceso incluye la palabra
    // anterior si la separa un único blanco.
    if count > 0 && (gesture == DeleteRight || (gesture == DeleteLeft && count > 1)) {
        return count;
    }
    let Some(kind @ (Word | Separator)) = parts.next() else {
        return count;
    };
    let mut run = 1;
    while parts.next_if_eq(&kind).is_some() {
        run += 1;
    }
    // El movimiento atraviesa un separador simple en «obj.campo».
    if !deleting && kind == Separator && run == 1 {
        while parts.next_if_eq(&Word).is_some() {
            run += 1;
        }
    }
    count + run
}

impl Editor {
    /// Extiende ambos extremos a palabras completas sin perder el sentido del arrastre.
    pub fn word_selection(&self, range: Selection) -> Result<Selection, Error> {
        let first = self.word_at(range.anchor)?;
        if range.anchor == range.head {
            return Ok(first);
        }
        let last = self.word_at(range.head)?;
        Ok(if range.anchor < range.head {
            Selection {
                anchor: first.anchor,
                head: last.head,
            }
        } else {
            Selection {
                anchor: first.head,
                head: last.anchor,
            }
        })
    }

    fn word_at(&self, at: Position) -> Result<Selection, Error> {
        let (left, right) = self.parts_at(at)?;
        let mut before = left.graphemes(true).rev().map(classify).peekable();
        let mut after = right.graphemes(true).map(classify).peekable();
        let kind = before.peek().max(after.peek()).copied();
        let Some(kind @ (Kind::Word | Kind::Separator | Kind::Space)) = kind else {
            return Ok(Selection {
                anchor: at,
                head: at,
            });
        };
        Ok(Selection {
            anchor: Position(at.0 - before.take_while(|k| *k == kind).count()),
            head: Position(at.0 + after.take_while(|k| *k == kind).count()),
        })
    }

    fn parts_at(&self, at: Position) -> Result<(&str, &str), Error> {
        self.doc
            .text()
            .split_at_checked(self.doc.byte_offset(at)?)
            .ok_or(Error::InvalidPosition(at))
    }

    pub(super) fn delete_word(&mut self, backward: bool) -> Result<(), Error> {
        let selection = self.selection();
        if selection.anchor != selection.head {
            return self.execute(Command::Delete { backward });
        }
        let head = selection.head;
        let edge = self.word_boundary(if backward {
            Gesture::DeleteLeft
        } else {
            Gesture::DeleteRight
        })?;
        if edge == head {
            return Ok(());
        }
        let start = head.min(edge);
        let row = self.doc.utf16_position(start)?.line;
        let from = self.doc.byte_offset(start)?;
        let to = self.doc.byte_offset(head.max(edge))?;
        // Conservar el cursor anterior incluso al borrar hacia adelante.
        self.edit_ranges(row, [(from..to, "")])
    }

    pub(super) fn word_boundary(&self, gesture: Gesture) -> Result<Position, Error> {
        let head = self.selection().head;
        let (left, right) = self.parts_at(head)?;
        Ok(
            if matches!(gesture, Gesture::MoveLeft | Gesture::DeleteLeft) {
                Position(head.0 - distance(left.graphemes(true).rev().map(classify), gesture))
            } else {
                Position(head.0 + distance(right.graphemes(true).map(classify), gesture))
            },
        )
    }
}
