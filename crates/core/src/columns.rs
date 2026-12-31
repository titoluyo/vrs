//! Resumen de la última línea de un bloque, relativo al bloque anterior.

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum TabSize {
    One,
    Two,
    Three,
    #[default]
    Four,
    Five,
    Six,
    Seven,
    Eight,
}

impl TabSize {
    pub const ALL: [Self; 8] = [
        Self::One,
        Self::Two,
        Self::Three,
        Self::Four,
        Self::Five,
        Self::Six,
        Self::Seven,
        Self::Eight,
    ];

    pub const fn width(self) -> usize {
        self as usize + 1
    }
}

pub const TAB_SIZE: usize = TabSize::Four.width();

/// El prefijo antes del primer tabulador y el sufijo después del último
/// son comunes a todos los anchos. Solo las paradas dependen del perfil.
/// Cambiar de perfil no vuelve a recorrer el documento ni invalida el índice.
#[derive(Default, Copy, Clone)]
pub(super) struct Columns {
    leading: usize,
    aligned: [usize; TabSize::ALL.len()],
    trailing: usize,
}

impl Columns {
    pub fn advance(&mut self, scalars: usize) {
        if self.aligned[0] == 0 {
            self.leading += scalars;
        } else {
            self.trailing += scalars;
        }
    }

    pub fn tab(&mut self) {
        for size in TabSize::ALL {
            let width = size.width();
            self.aligned[size as usize] += self.trailing - self.trailing % width + width;
        }
        self.trailing = 0;
    }

    pub fn append(&mut self, next: Self) {
        self.advance(next.leading);
        if next.aligned[0] != 0 {
            for size in TabSize::ALL {
                let i = size as usize;
                self.aligned[i] += self.trailing - self.trailing % size.width() + next.aligned[i];
            }
            self.trailing = next.trailing;
        }
    }

    pub fn column(self, size: TabSize) -> usize {
        let aligned = self.aligned[size as usize];
        if aligned == 0 {
            self.leading
        } else {
            self.leading - self.leading % size.width() + aligned + self.trailing
        }
    }
}
