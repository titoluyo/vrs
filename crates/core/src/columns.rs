//! Resumen de la última línea de un bloque, relativo al bloque anterior.

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum TabSize {
    Two,
    #[default]
    Four,
    Eight,
}

impl TabSize {
    pub const fn width(self) -> usize {
        match self {
            Self::Two => 2,
            Self::Four => 4,
            Self::Eight => 8,
        }
    }
}

pub const TAB_SIZE: usize = TabSize::Four.width();

/// Antes del primer tabulador la longitud es común a todos los perfiles.
/// Después basta el avance desde una parada alineada para cada ancho.
/// Cambiar de perfil no vuelve a recorrer el documento ni invalida el índice.
#[derive(Default, Copy, Clone)]
pub(super) struct Columns {
    leading: usize,
    aligned: [usize; 3],
}

impl Columns {
    const SIZES: [TabSize; 3] = [TabSize::Two, TabSize::Four, TabSize::Eight];

    pub fn advance(&mut self, scalars: usize) {
        if self.aligned[0] == 0 {
            self.leading += scalars;
        } else {
            for column in &mut self.aligned {
                *column += scalars;
            }
        }
    }

    pub fn tab(&mut self) {
        for size in Self::SIZES {
            let column = &mut self.aligned[size as usize];
            *column += size.width() - *column % size.width();
        }
    }

    pub fn append(&mut self, next: Self) {
        self.advance(next.leading);
        if next.aligned[0] != 0 {
            for size in Self::SIZES {
                let i = size as usize;
                self.aligned[i] =
                    self.aligned[i] - self.aligned[i] % size.width() + next.aligned[i];
            }
        }
    }

    pub fn column(self, size: TabSize) -> usize {
        let aligned = self.aligned[size as usize];
        if aligned == 0 {
            self.leading
        } else {
            self.leading - self.leading % size.width() + aligned
        }
    }
}
