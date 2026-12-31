#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Key {
    J,
    Backslash,
    BracketLeft,
    BracketRight,
    Num0,
    Num1,
    Num2,
    P,
    G,
    R,
    Space,
    F12,
    X,
    I,
    N,
    O,
    S,
    F,
    W,
    Q,
    E,
    Tab,
    B,
    Z,
    A,
    Home,
    End,
    K,
    F1,
    Y,
    Escape,
    Enter,
    Delete,
    Backspace,
    PageUp,
    PageDown,
    ArrowUp,
    ArrowDown,
    ArrowLeft,
    ArrowRight,
    Other,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Platform {
    Linux,
    Windows,
    MacOS,
}

impl Platform {
    pub fn current() -> Self {
        if cfg!(target_os = "macos") {
            Self::MacOS
        } else if cfg!(windows) {
            Self::Windows
        } else {
            Self::Linux
        }
    }

    pub fn primary(self, key: Key) -> Stroke {
        if self == Self::MacOS {
            Stroke {
                meta: true,
                ..Stroke::plain(key)
            }
        } else {
            Stroke::control(key)
        }
    }
}

/// Modificadores físicos. Ctrl y la tecla de sistema se mantienen separados.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Stroke {
    pub key: Key,
    pub ctrl: bool,
    pub meta: bool,
    pub alt: bool,
    pub shift: bool,
}

impl Stroke {
    pub fn plain(key: Key) -> Self {
        Self {
            key,
            ctrl: false,
            meta: false,
            alt: false,
            shift: false,
        }
    }

    pub fn control(key: Key) -> Self {
        Self {
            ctrl: true,
            ..Self::plain(key)
        }
    }

    /// El adaptador ya separó AltGr de Alt. En macOS Option produce texto.
    pub fn allows_text(self, platform: Platform) -> bool {
        !self.ctrl && !self.meta && (!self.alt || platform == Platform::MacOS)
    }

    pub fn label(self) -> String {
        let primary = if self.meta {
            "⌘+"
        } else if self.ctrl {
            "Ctrl+"
        } else {
            ""
        };
        let alt = if self.alt { "Alt+" } else { "" };
        let shift = if self.shift { "Mayús+" } else { "" };
        let name = match self.key {
            Key::Space => "Espacio",
            Key::BracketLeft => "[",
            Key::BracketRight => "]",
            Key::Num0 => "0",
            Key::Num1 => "1",
            Key::Num2 => "2",
            key => return format!("{primary}{alt}{shift}{key:?}"),
        };
        format!("{primary}{alt}{shift}{name}")
    }
}
