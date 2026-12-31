use crate::{Focus, Key, Platform, Stroke};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Palette,
    QuickOpen,
    Split,
    GroupOne,
    GroupTwo,
    GoLine,
    Server,
    FocusSide,
    CloseSide,
    MoveSide,
    ShowExplorer,
    Extensions,
    ImportExtension,
    Complete,
    Definition,
    SearchFile,
    SearchProject,
    New,
    Open,
    Folder,
    Save,
    SaveAs,
    Close,
    CloseWindow,
    Quit,
    Next,
    Previous,
    NextEditor,
    PreviousEditor,
    NextEditorInGroup,
    PreviousEditorInGroup,
    Panel,
    Secondary,
    Bottom,
    MaximizePanel,
    ClearCommandHistory,
    IndentationToSpaces,
    IndentationToTabs,
    InsertLineAbove,
    InsertLineBelow,
    Undo,
    Redo,
    All,
    First,
    Last,
    Keyboard,
}

pub struct Binding {
    action: Action,
    title: &'static str,
    key: Key,
    shift: bool,
}

use Action::*;
pub const BINDINGS: &[Binding] = &[
    Binding {
        action: Bottom,
        title: "Mostrar u ocultar panel",
        key: Key::J,
        shift: false,
    },
    Binding {
        action: Split,
        title: "Dividir editor",
        key: Key::Backslash,
        shift: false,
    },
    Binding {
        action: GroupOne,
        title: "Enfocar primer grupo",
        key: Key::Num1,
        shift: false,
    },
    Binding {
        action: GroupTwo,
        title: "Enfocar segundo grupo",
        key: Key::Num2,
        shift: false,
    },
    Binding {
        action: QuickOpen,
        title: "Abrir rápidamente",
        key: Key::P,
        shift: false,
    },
    Binding {
        action: GoLine,
        title: "Ir a la línea",
        key: Key::G,
        shift: false,
    },
    Binding {
        action: Palette,
        title: "Mostrar paleta de comandos",
        key: Key::P,
        shift: true,
    },
    Binding {
        action: Server,
        title: "Iniciar o detener rust-analyzer en proyecto de confianza",
        key: Key::R,
        shift: true,
    },
    Binding {
        action: Complete,
        title: "Autocompletar",
        key: Key::Space,
        shift: false,
    },
    Binding {
        action: Definition,
        title: "Ir a definición",
        key: Key::F12,
        shift: false,
    },
    Binding {
        action: FocusSide,
        title: "Enfocar barra lateral principal",
        key: Key::Num0,
        shift: false,
    },
    Binding {
        action: ShowExplorer,
        title: "Mostrar explorador",
        key: Key::E,
        shift: true,
    },
    Binding {
        action: Extensions,
        title: "Extensiones: temas y fragmentos",
        key: Key::X,
        shift: true,
    },
    Binding {
        action: ImportExtension,
        title: "Importar extensión de VS Code",
        key: Key::I,
        shift: true,
    },
    Binding {
        action: New,
        title: "Nuevo archivo",
        key: Key::N,
        shift: false,
    },
    Binding {
        action: Open,
        title: "Abrir archivo",
        key: Key::O,
        shift: false,
    },
    Binding {
        action: Folder,
        title: "Abrir carpeta",
        key: Key::O,
        shift: true,
    },
    Binding {
        action: Save,
        title: "Guardar archivo",
        key: Key::S,
        shift: false,
    },
    Binding {
        action: SaveAs,
        title: "Guardar como…",
        key: Key::S,
        shift: true,
    },
    Binding {
        action: SearchFile,
        title: "Buscar en archivo",
        key: Key::F,
        shift: false,
    },
    Binding {
        action: SearchProject,
        title: "Buscar en carpeta",
        key: Key::F,
        shift: true,
    },
    Binding {
        action: Close,
        title: "Cerrar pestaña",
        key: Key::W,
        shift: false,
    },
    Binding {
        action: CloseWindow,
        title: "Cerrar ventana",
        key: Key::W,
        shift: true,
    },
    Binding {
        action: Next,
        title: "Pestaña siguiente",
        key: Key::Tab,
        shift: false,
    },
    Binding {
        action: Previous,
        title: "Pestaña anterior",
        key: Key::Tab,
        shift: true,
    },
    Binding {
        action: NextEditor,
        title: "Abrir editor siguiente",
        key: Key::PageDown,
        shift: false,
    },
    Binding {
        action: PreviousEditor,
        title: "Abrir editor anterior",
        key: Key::PageUp,
        shift: false,
    },
    Binding {
        action: NextEditorInGroup,
        title: "Abrir editor siguiente en el grupo",
        key: Key::PageDown,
        shift: false,
    },
    Binding {
        action: PreviousEditorInGroup,
        title: "Abrir editor anterior en el grupo",
        key: Key::PageUp,
        shift: false,
    },
    Binding {
        action: Panel,
        title: "Mostrar u ocultar barra lateral principal",
        key: Key::B,
        shift: false,
    },
    Binding {
        action: Secondary,
        title: "Mostrar u ocultar barra lateral secundaria",
        key: Key::B,
        shift: false,
    },
    Binding {
        action: InsertLineAbove,
        title: "Insertar línea encima",
        key: Key::Enter,
        shift: true,
    },
    Binding {
        action: InsertLineBelow,
        title: "Insertar línea debajo",
        key: Key::Enter,
        shift: false,
    },
    Binding {
        action: Undo,
        title: "Deshacer",
        key: Key::Z,
        shift: false,
    },
    Binding {
        action: Redo,
        title: "Rehacer",
        key: Key::Z,
        shift: true,
    },
    Binding {
        action: All,
        title: "Seleccionar todo",
        key: Key::A,
        shift: false,
    },
    Binding {
        action: First,
        title: "Ir al inicio del documento",
        key: Key::Home,
        shift: false,
    },
    Binding {
        action: Last,
        title: "Ir al final del documento",
        key: Key::End,
        shift: false,
    },
    Binding {
        action: Keyboard,
        title: "Métodos abreviados de teclado",
        key: Key::K,
        shift: false,
    },
    Binding {
        action: Quit,
        title: "Salir",
        key: Key::Q,
        shift: false,
    },
];

impl Binding {
    pub fn action(&self) -> Action {
        self.action
    }
    pub fn title(&self) -> &'static str {
        self.title
    }

    fn first(&self, platform: Platform) -> Option<Stroke> {
        // En Windows Ctrl+Q está reservado para Quick Open View.
        if self.action == Quit && platform == Platform::Windows {
            return None;
        }
        if matches!(self.action, NextEditorInGroup | PreviousEditorInGroup) {
            return Some(platform.primary(Key::K));
        }
        Some(self.stroke(platform))
    }

    fn stroke(&self, platform: Platform) -> Stroke {
        if platform == Platform::MacOS && matches!(self.key, Key::PageUp | Key::PageDown) {
            let arrow = if self.key == Key::PageDown {
                Key::ArrowRight
            } else {
                Key::ArrowLeft
            };
            return Stroke {
                alt: true,
                ..platform.primary(arrow)
            };
        }
        let mut stroke = match self.key {
            Key::F12 => Stroke::plain(self.key),
            Key::Tab | Key::Space | Key::G => Stroke::control(self.key),
            _ => platform.primary(self.key),
        };
        stroke.shift = self.shift;
        stroke.alt = self.action == Secondary;
        stroke
    }

    /// Otra pulsación completa para la misma acción, sin prefijo.
    pub fn alternate(&self, platform: Platform) -> Option<Stroke> {
        if platform != Platform::MacOS {
            return None;
        }
        let key = match self.action {
            NextEditor => Key::BracketRight,
            PreviousEditor => Key::BracketLeft,
            _ => return None,
        };
        Some(Stroke {
            shift: true,
            ..platform.primary(key)
        })
    }

    pub(crate) fn second(&self, platform: Platform) -> Option<Stroke> {
        match self.action {
            Keyboard => Some(platform.primary(Key::S)),
            NextEditorInGroup | PreviousEditorInGroup => Some(self.stroke(platform)),
            _ => None,
        }
    }

    /// Focos que admiten iniciar este atajo sin una secuencia pendiente.
    pub fn enabled(&self, focus: Focus) -> bool {
        match focus {
            Focus::Editor | Focus::EditorWithSearch => true,
            Focus::SearchField => matches!(
                self.action,
                SearchFile | SearchProject | Panel | Secondary | FocusSide | ShowExplorer | Quit
            ),
            Focus::PanelBody => matches!(
                self.action,
                QuickOpen
                    | Palette
                    | Bottom
                    | Secondary
                    | FocusSide
                    | ShowExplorer
                    | CloseWindow
                    | Quit
            ),
            Focus::Explorer => matches!(
                self.action,
                QuickOpen
                    | Palette
                    | GroupOne
                    | GroupTwo
                    | Next
                    | Previous
                    | NextEditor
                    | PreviousEditor
                    | Panel
                    | Secondary
                    | Bottom
                    | FocusSide
                    | ShowExplorer
                    | Extensions
                    | SearchProject
                    | Open
                    | Folder
                    | New
                    | CloseWindow
                    | Quit
            ),
            Focus::Extensions => matches!(
                self.action,
                GroupOne | Panel | Secondary | FocusSide | ShowExplorer | Quit
            ),
            Focus::TabSwitcher => matches!(self.action, Next | Previous),
            Focus::Composing | Focus::Blocked => false,
        }
    }

    pub fn strokes(&self, platform: Platform) -> impl Iterator<Item = Stroke> {
        self.first(platform)
            .into_iter()
            .chain(self.second(platform))
    }

    pub fn shortcut(&self, platform: Platform) -> String {
        let Some(first) = self.first(platform) else {
            return String::new();
        };
        match self.second(platform) {
            Some(second) => format!("{} {}", first.label(), second.label()),
            None => first.label(),
        }
    }

    pub fn hint(&self) -> String {
        let shortcut = self.shortcut(Platform::current());
        if shortcut.is_empty() {
            self.title.to_owned()
        } else {
            format!("{} · {shortcut}", self.title)
        }
    }
}

pub(crate) fn binding(platform: Platform, stroke: Stroke) -> Option<&'static Binding> {
    let primary = BINDINGS.iter().find(|b| b.first(platform) == Some(stroke));
    if primary.is_some() || platform != Platform::MacOS {
        return primary;
    }
    BINDINGS
        .iter()
        .find(|b| b.alternate(platform) == Some(stroke))
}

pub fn filtered(query: &str) -> Vec<&'static Binding> {
    let words = query.to_lowercase();
    BINDINGS
        .iter()
        .filter(|b| {
            let title = b.title.to_lowercase();
            b.action != Palette
                && (b.action.id().eq_ignore_ascii_case(query.trim())
                    || words.split_whitespace().all(|word| title.contains(word)))
        })
        .collect()
}

impl Action {
    pub const UNBOUND: &[(Self, &'static str)] = &[
        (IndentationToSpaces, "Convertir sangría en espacios"),
        (IndentationToTabs, "Convertir sangría en tabuladores"),
        (CloseSide, "Cerrar barra lateral principal"),
        (MoveSide, "Alternar posición de la barra lateral principal"),
        (MaximizePanel, "Alternar panel maximizado"),
        (ClearCommandHistory, "Borrar historial de comandos"),
    ];

    /// Las acciones sin combinación asignada también se pueden invocar por ID.
    pub fn by_id(id: &str) -> Option<Self> {
        BINDINGS
            .iter()
            .map(Binding::action)
            .chain(Self::UNBOUND.iter().map(|&(action, _)| action))
            .find(|action| action.id() == id)
    }

    /// Identificadores estables para filtrar la paleta y enlazar los menús.
    pub fn id(self) -> &'static str {
        match self {
            Palette => "workbench.action.showCommands",
            QuickOpen => "workbench.action.quickOpen",
            Split => "workbench.action.splitEditor",
            GroupOne => "workbench.action.focusFirstEditorGroup",
            GroupTwo => "workbench.action.focusSecondEditorGroup",
            GoLine => "workbench.action.gotoLine",
            Server => "vrs.toggleRustAnalyzer",
            FocusSide => "workbench.action.focusSideBar",
            CloseSide => "workbench.action.closeSidebar",
            MoveSide => "workbench.action.toggleSidebarPosition",
            ShowExplorer => "workbench.view.explorer",
            Extensions => "workbench.view.extensions",
            ImportExtension => "vrs.importExtension",
            Complete => "editor.action.triggerSuggest",
            Definition => "editor.action.revealDefinition",
            SearchFile => "actions.find",
            SearchProject => "workbench.action.findInFiles",
            New => "workbench.action.files.newUntitledFile",
            Open => "workbench.action.files.openFile",
            Folder => "workbench.action.files.openFolder",
            Save => "workbench.action.files.save",
            SaveAs => "workbench.action.files.saveAs",
            Close => "workbench.action.closeActiveEditor",
            CloseWindow => "workbench.action.closeWindow",
            Quit => "workbench.action.quit",
            Next => "workbench.action.quickOpenPreviousRecentlyUsedEditorInGroup",
            Previous => "workbench.action.quickOpenLeastRecentlyUsedEditorInGroup",
            NextEditor => "workbench.action.nextEditor",
            PreviousEditor => "workbench.action.previousEditor",
            NextEditorInGroup => "workbench.action.nextEditorInGroup",
            PreviousEditorInGroup => "workbench.action.previousEditorInGroup",
            Panel => "workbench.action.toggleSidebarVisibility",
            Secondary => "workbench.action.toggleAuxiliaryBar",
            Bottom => "workbench.action.togglePanel",
            ClearCommandHistory => "workbench.action.clearCommandHistory",
            MaximizePanel => "workbench.action.toggleMaximizedPanel",
            IndentationToSpaces => "editor.action.indentationToSpaces",
            IndentationToTabs => "editor.action.indentationToTabs",
            InsertLineAbove => "editor.action.insertLineBefore",
            InsertLineBelow => "editor.action.insertLineAfter",
            Undo => "undo",
            Redo => "redo",
            All => "editor.action.selectAll",
            First => "cursorTop",
            Keyboard => "workbench.action.openGlobalKeybindings",
            Last => "cursorBottom",
        }
    }
    pub fn hint(self) -> String {
        BINDINGS
            .iter()
            .find(|b| b.action == self)
            .map(Binding::hint)
            .unwrap_or_default()
    }
}
