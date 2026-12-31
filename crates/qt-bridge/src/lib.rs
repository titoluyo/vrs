#![deny(unsafe_code)]
//! Frontera de la sesión de Qt. El hilo de la ventana es el único propietario.
mod actions;
mod extensions;
mod language;
mod navigation;
mod panes;
mod picker;
mod search;
mod style;
mod tab_labels;
mod text;
use vrs_app::{Documents, Opened};
use vrs_workspace::{OpenMode, Workspace};

// SAFETY: CXX genera los adaptadores ABI. El código propio no desreferencia
// punteros. Box posee la sesión y todos los resultados son valores propios.
// Las referencias recibidas solo viven durante una llamada en el hilo de UI.
#[expect(unsafe_code, reason = "Enlace extern Rust generado por CXX")]
mod generated {
    use super::{Session, session};
    #[cxx::bridge(namespace = "vrs")]
    pub(super) mod ffi {
        struct Progress {
            indexed: usize,
            bytes: usize,
            lines: usize,
            revision: u64,
        }

        #[derive(Clone, Copy, PartialEq, Eq)]
        struct Point {
            row: usize,
            column: usize,
        }

        enum PointerSpan {
            Words,
            Lines,
            ToLine,
        }

        #[derive(Default)]
        struct RowUpdate {
            single: bool,
            row: usize,
        }

        struct LineTarget {
            valid: bool,
            pending: bool,
            explicit_column: bool,
            position: Point,
        }

        struct Node {
            name: String,
            depth: usize,
            directory: bool,
            expanded: bool,
        }

        struct Tree {
            generation: u64,
            root: String,
            nodes: Vec<Node>,
        }

        struct TreeFocus {
            generation: u64,
            selected: bool,
            row: usize,
        }

        struct DropResult {
            files: bool,
            project: bool,
            errors: Vec<String>,
        }

        struct Tab {
            token: usize,
            name: String,
            detail: String,
            path: String,
            preview: bool,
            dirty: bool,
            selected: bool,
        }
        enum TabAction {
            Focus,
            Pin,
            Close,
            CloseRecent,
            Split,
        }

        struct Clip {
            text: String,
            line: bool,
            target: ClipTarget,
        }

        #[derive(PartialEq, Eq)]
        struct ClipTarget {
            active: usize,
            token: usize,
            revision: u64,
            anchor: usize,
            head: usize,
        }

        enum ClipMode {
            Unknown,
            Selection,
            Line,
        }

        struct Pane {
            language: String,
            group: usize,
            blank: bool,
            token: usize,
            active: bool,
            dirty: bool,
            title: String,
            eol: String,
            state: Progress,
            status_column: usize,
            tab_size: usize,
            insert_spaces: bool,
            selected_scalars: usize,
            head: Point,
            anchor: Point,
        }

        enum Button {
            J,
            Backslash,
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
            BracketLeft,
            BracketRight,
        }

        struct Input {
            button: Button,
            ctrl: bool,
            meta: bool,
            alt: bool,
            shift: bool,
            page: usize,
            text: String,
        }

        #[derive(PartialEq, Eq, Debug)]
        enum Task {
            Ignored,
            Refresh,
            Reveal,
            Split,
            Find,
            FindProject,
            CloseSearch,
            GoLine,
            Indentation,
            TabWidth,
            Quick,
            Palette,
            Keyboard,
            Language,
            Explorer,
            Extensions,
            Import,
            Imported,
            Cut,
            Waiting,
            Sidebar,
            FocusSide,
            CloseSide,
            MoveSide,
            Secondary,
            Panel,
            MaximizePanel,
            ConfirmClearHistory,
            Folder,
            Project,
            Open,
            SaveAs,
            Confirm,
            Exit,
        }

        struct Keybinding {
            id: String,
            context: String,
            title: String,
            keys: String,
            recent: bool,
            similar: bool,
            marks: Vec<FileMark>,
        }
        #[derive(Debug, PartialEq, Eq)]
        struct FileMark {
            start: usize,
            length: usize,
        }
        #[derive(Debug, PartialEq, Eq)]
        struct FileRow {
            id: usize,
            label: String,
            marks: Vec<FileMark>,
        }
        struct IndentOption {
            title: String,
            section: String,
            marks: Vec<FileMark>,
            selected: bool,
        }
        struct Matches {
            indentation: Vec<IndentOption>,
            task: Task,
            bindings: Vec<Keybinding>,
            rows: Vec<FileRow>,
            pending: bool,
            generation: u64,
        }
        enum ResourceKind {
            Notice,
            Theme,
            Snippet,
            DefaultTheme,
        }
        struct Resource {
            kind: ResourceKind,
            package: usize,
            index: usize,
            label: String,
            selected: bool,
        }
        struct Resources {
            version: u64,
            entries: Vec<Resource>,
        }
        struct Colors {
            version: u64,
            background: u32,
            foreground: u32,
            gutter: u32,
            active_gutter: u32,
            line_background: u32,
            line_border: u32,
            cursor: u32,
            selection: u32,
            inactive_selection: u32,
            selection_foreground: u32,
            override_selection_foreground: bool,
        }
        struct Span {
            row: usize,
            start: usize,
            length: usize,
            rgb: u32,
        }
        struct Highlights {
            pending: bool,
            spans: Vec<Span>,
        }
        struct LanguageUpdate {
            running: bool,
            ready: bool,
            message: String,
            changed: bool,
            problems: Vec<String>,
            generation: u64,
            suggestions: Vec<String>,
            menu: u64,
            reveal: bool,
        }
        struct SearchUpdate {
            rows: Vec<String>,
            status: String,
            pending: bool,
        }
        #[derive(Default)]
        struct TextChange {
            start: usize,
            removed: String,
            inserted: String,
        }
        enum LineQuery {
            Previous,
            Current,
            Following,
        }
        #[derive(Default)]
        struct TextLine {
            found: bool,
            start: usize,
            text: String,
        }
        struct InputContext {
            text: String,
            cursor: usize,
            anchor: usize,
        }

        struct Offsets {
            head: usize,
            anchor: usize,
        }
        struct Directive {
            task: Task,
            question: u64,
            saved: bool,
            // Solo Task::Split identifica la vista de origen. Cero también es válido.
            split_from: usize,
        }
        enum Choice {
            Cancel,
            Save,
            Discard,
            Path,
        }

        extern "Rust" {
            type Session;
            fn session() -> Box<Session>;
            fn indentation_picker(self: &mut Session, token: usize) -> Result<Directive>;
            fn set_indentation(
                self: &mut Session,
                token: usize,
                spaces: bool,
                width: usize,
            ) -> Result<()>;
            fn open_file(self: &mut Session, path: &str) -> Result<()>;
            fn drop_paths(
                self: &mut Session,
                token: usize,
                paths: Vec<String>,
            ) -> Result<DropResult>;
            fn open_project(self: &mut Session, path: &str) -> Result<()>;
            fn tree(self: &Session) -> Tree;
            fn tree_focus(self: &mut Session) -> Result<TreeFocus>;
            fn reload(self: &mut Session) -> Result<()>;
            fn explore(
                self: &mut Session,
                generation: u64,
                row: usize,
                permanent: bool,
            ) -> Result<Directive>;
            fn group_tabs(self: &Session, group: usize) -> Result<Vec<Tab>>;
            fn recent(self: &Session) -> Result<Vec<Tab>>;
            fn tab(self: &mut Session, token: usize, action: TabAction) -> Result<Directive>;
            fn finish_cycle(self: &mut Session, commit: bool) -> Result<bool>;
            fn command(self: &mut Session, id: &str) -> Result<Directive>;
            fn finish_location(self: &mut Session) -> Result<bool>;
            fn progress(self: &Session, advance: bool) -> Progress;
            fn panes(self: &Session, advance: bool) -> Result<Vec<Pane>>;
            fn row_update(self: &Session, token: usize, previous: u64) -> RowUpdate;
            fn visible(self: &Session, token: usize, first: usize, count: usize) -> Vec<String>;
            fn panel_key(self: &mut Session, input: Input) -> Result<Directive>;
            fn explorer_key(self: &mut Session, input: Input) -> Result<Directive>;
            fn extension_key(self: &mut Session, input: Input) -> Result<Directive>;
            fn press(self: &mut Session, token: usize, input: Input) -> Result<Directive>;
            fn select_span(
                self: &mut Session,
                token: usize,
                anchor: Point,
                head: Point,
                span: PointerSpan,
            ) -> Result<()>;
            fn point(self: &mut Session, token: usize, position: Point, extend: bool)
            -> Result<()>;
            fn language_update(self: &mut Session, blocked: bool) -> Result<LanguageUpdate>;
            fn problem(self: &mut Session, generation: u64, row: usize) -> Result<Directive>;
            fn complete(self: &mut Session, menu: u64, row: usize) -> Result<Directive>;
            fn dismiss_suggestions(self: &mut Session);
            fn resources(self: &Session) -> Resources;
            fn resource(
                self: &mut Session,
                version: u64,
                kind: ResourceKind,
                package: usize,
                index: usize,
            ) -> Result<Directive>;
            fn colors(self: &Session) -> Colors;
            fn highlights(
                self: &mut Session,
                token: usize,
                first: usize,
                count: usize,
            ) -> Highlights;
            fn search_key(self: &mut Session, input: Input) -> Result<Directive>;
            fn search(self: &mut Session, query: &str, project: bool) -> Result<u64>;
            fn search_update(
                self: &mut Session,
                generation: u64,
                first: usize,
            ) -> Result<SearchUpdate>;
            fn search_hit(self: &mut Session, generation: u64, row: usize) -> Result<Directive>;
            fn stop_search(self: &mut Session, close: bool);
            fn set_keybinding_precedence(self: &mut Session, enabled: bool);
            fn filter_visible(
                self: &mut Session,
                query: &str,
                primary_visible: bool,
            ) -> Result<Matches>;
            fn forget_recent(self: &mut Session, generation: u64, row: usize) -> Result<()>;
            fn choose(self: &mut Session, generation: u64, row: usize) -> Result<Directive>;
            fn choose_beside(self: &mut Session, generation: u64, row: usize) -> Result<Directive>;
            fn clear_command_history(self: &mut Session);
            fn cancel_input(self: &mut Session);
            fn prepare_copy(self: &Session, token: usize) -> Result<Clip>;
            fn copied(self: &mut Session, clip: &Clip, cut: bool) -> Result<()>;
            fn clip_target(self: &Session, token: usize) -> Result<ClipTarget>;
            fn paste(
                self: &mut Session,
                target: &ClipTarget,
                text: &str,
                mode: ClipMode,
            ) -> Result<()>;
            fn paste_primary(
                self: &mut Session,
                target: &ClipTarget,
                point: Point,
                text: &str,
            ) -> Result<()>;
            fn selected(self: &Session, token: usize) -> Result<String>;
            fn primary_selection(self: &Session, token: usize) -> Result<String>;
            fn insert(self: &mut Session, token: usize, text: &str) -> Result<()>;
            fn text_change(self: &Session, token: usize, previous: u64) -> Result<TextChange>;
            fn input_context(self: &Session, token: usize) -> Result<InputContext>;
            fn offsets(self: &Session, token: usize) -> Result<Offsets>;
            fn length(self: &Session, token: usize) -> Result<usize>;
            fn range(self: &Session, token: usize, start: usize, end: usize) -> Result<String>;
            fn text_line(
                self: &Session,
                token: usize,
                offset: usize,
                query: LineQuery,
            ) -> Result<TextLine>;
            fn location(self: &Session, token: usize, offset: usize) -> Result<Point>;
            fn offset(self: &Session, token: usize, point: Point) -> Result<usize>;
            fn apply_range(
                self: &mut Session,
                token: usize,
                start: usize,
                end: usize,
                replace: bool,
                text: &str,
            ) -> Result<()>;
            fn line_target(self: &Session, token: usize, query: &str) -> Result<LineTarget>;
            fn close_window(self: &mut Session) -> Result<Directive>;
            fn confirmation_target(self: &Session, question: u64) -> Result<String>;
            fn answer(
                self: &mut Session,
                question: u64,
                choice: Choice,
                path: &str,
            ) -> Result<Directive>;
        }
    }
}
use generated::ffi;

#[derive(Default)]
struct Session {
    documents: Documents,
    line_copy: vrs_app::LineCopy,
    tabs: Workspace,
    resolver: vrs_commands::Resolver,
    navigation: navigation::Navigation,
    picker: picker::Picker,
    finder: search::Finder,
    language: language::Language,
    extensions: extensions::Extensions,
}

#[derive(Debug, thiserror::Error)]
enum Error {
    #[error(transparent)]
    App(#[from] vrs_app::Error),
    #[error("Selecciona un archivo de texto")]
    Folder,
    #[error(transparent)]
    Registry(#[from] vrs_workspace::Error),
    #[error(transparent)]
    Edit(#[from] vrs_editor::Error),
    #[error("La posición está fuera del documento o divide un grafema")]
    Position,
    #[error("Error al importar · {0}")]
    Import(#[from] vrs_services::extensions::ImportError),
    #[error("rust-analyzer · {0}")]
    Language(#[source] std::io::Error),
    #[error("Inicia rust-analyzer en un proyecto de confianza")]
    NoServer,
    #[error("Abre una carpeta para buscar en el proyecto")]
    NoProject,
    #[error("El texto cambió. Repite la búsqueda.")]
    StaleHit,
    #[error("Error al leer la carpeta · {0}")]
    Directory(#[from] std::io::Error),
}

fn session() -> Box<Session> {
    Box::default()
}

impl Session {
    fn open_file(&mut self, path: &str) -> Result<(), Error> {
        match self
            .documents
            .open(&mut self.tabs, path.into(), OpenMode::Permanent)?
        {
            Opened::File(_) => Ok(()),
            Opened::Folder(_) => Err(Error::Folder),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    type Result = std::result::Result<(), Box<dyn std::error::Error>>;

    #[test]
    fn bounded_progress_and_unicode_rows() -> Result {
        let dir = tempfile::tempdir()?;
        let file = dir.path().join("🦀.txt");
        let text = "e\u{301}👩🏽‍💻\r\n".repeat(30000);
        fs::write(&file, &text)?;
        let mut model = session();
        model.open_file(file.to_str().unwrap())?;
        let start = model.progress(true);
        assert_eq!(start.bytes, text.len());
        assert!(start.indexed > 0 && start.indexed < start.bytes);
        assert!(
            model
                .visible(model.tabs.active().token(), usize::MAX, 1)
                .is_empty()
        );
        assert_eq!(
            model.visible(model.tabs.active().token(), 0, 1),
            ["e\u{301}👩🏽‍💻"]
        );
        assert_eq!(model.progress(false).indexed, start.indexed);
        let mut progress = start;
        while progress.indexed < progress.bytes {
            let next = model.progress(true);
            assert!(next.indexed > progress.indexed);
            progress = next;
        }
        assert_eq!(progress.lines, 30001);
        assert_eq!(
            model.visible(model.tabs.active().token(), 29999, 5),
            ["e\u{301}👩🏽‍💻", ""]
        );
        Ok(())
    }

    #[test]
    fn failed_open_preserves_last_success_and_session_can_drop_while_indexing() -> Result {
        let dir = tempfile::tempdir()?;
        let file = dir.path().join("test.txt");
        fs::write(&file, "a\n".repeat(100000))?;
        let bad = dir.path().join("invalid.bin");
        fs::write(&bad, [0xff])?;
        for _ in 0..4 {
            let mut model = session();
            model.open_file(file.to_str().unwrap())?;
            assert!(model.open_file(bad.to_str().unwrap()).is_err());
            assert!(matches!(
                model.open_file(dir.path().to_str().unwrap()),
                Err(Error::Folder)
            ));
            assert_eq!(model.visible(model.tabs.active().token(), 0, 1), ["a"]);
            assert!(model.progress(false).indexed < model.progress(false).bytes);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "tests.rs"]
mod interactions;
