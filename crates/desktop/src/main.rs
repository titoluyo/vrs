#![forbid(unsafe_code)]

mod colors;
mod commands;
mod documents;
mod extensions;
mod frame;
mod input;
mod lsp;
use commands::Picker;
use vrs_commands::{Action, Resolver};
mod project;
mod quick;
mod search;
use project::{Explorer, TabAction};
mod shaping;
mod shell;
mod view;
use vrs_workspace::{ViewId, Workspace};

use eframe::egui::{self, Context};
use egui_file_dialog::FileDialog;
use std::{env, path::PathBuf};
use view::View;
use vrs_editor::{Command, Target};

#[cfg(feature = "native-probe")]
mod native;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    #[cfg(feature = "native-probe")]
    if env::var_os("VRS_NATIVE_PROBE").is_some() {
        return native::run();
    }
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([1040., 720.])
            .with_min_inner_size([540., 340.]),
        ..Default::default()
    };
    eframe::run_native(
        "vrs",
        options,
        Box::new(|cc| Ok(Box::new(create(&cc.egui_ctx)))),
    )?;
    Ok(())
}
fn create(ctx: &Context) -> App {
    let startup = env::var_os("VRS_TIMINGS").map(|_| std::time::Instant::now());
    let paths = env::args_os().skip(1).map(PathBuf::from);
    shell::style(ctx);
    let mut app = App {
        startup,
        timings: startup.is_some(),
        ..Default::default()
    };
    app.dialog = app.dialog.labels(egui_file_dialog::FileDialogLabels {
        title_select_directory: "Abrir carpeta".into(),
        selected_directory: "Carpeta".into(),
        title_select_file: "Abrir archivo".into(),
        title_save_file: "Guardar archivo".into(),
        cancel: "Cancelar".into(),
        overwrite: "Reemplazar".into(),
        reload: "Recargar".into(),
        working_directory: "Ir al directorio de trabajo".into(),
        show_hidden: " Mostrar ocultos".into(),
        show_system_files: " Mostrar archivos del sistema".into(),
        heading_pinned: "Fijados".into(),
        heading_places: "Ubicaciones".into(),
        heading_devices: "Dispositivos".into(),
        heading_removable_devices: "Extraíbles".into(),
        home_dir: "Inicio".into(),
        desktop_dir: "Escritorio".into(),
        documents_dir: "Documentos".into(),
        downloads_dir: "Descargas".into(),
        pictures_dir: "Imágenes".into(),
        videos_dir: "Vídeos".into(),
        pin_folder: "Fijar".into(),
        unpin_folder: "Desfijar".into(),
        rename_pinned_folder: "Renombrar".into(),
        selected_file: "Archivo".into(),
        file_name: "Nombre".into(),
        file_filter_all_files: "Todos los archivos".into(),
        save_extension_any: "Cualquiera".into(),
        open_button: "Abrir".into(),
        save_button: "Guardar".into(),
        cancel_button: "Cancelar".into(),
        overwrite_file_modal_text: "ya existe. ¿Reemplazarlo?".into(),
        err_empty_file_name: "Falta el nombre del archivo".into(),
        err_empty_folder_name: "Falta el nombre de la carpeta".into(),
        err_file_exists: "El archivo ya existe".into(),
        err_directory_exists: "La carpeta ya existe".into(),
        ..Default::default()
    });
    app.arguments(paths);
    app
}

#[derive(Default)]
struct App {
    line_copy: vrs_app::LineCopy,
    tabs: Workspace,
    reveal_tab: bool,
    bottom: bool,
    extensions: extensions::Extensions,
    client: Option<lsp::Client>,
    menu: Option<lsp::Menu>,
    palette: Option<Picker>,
    quick: Option<quick::Quick>,
    cycle: Option<ViewId>,
    resolver: Resolver,
    tree: Explorer,
    search: search::Search,
    view: View,
    dialog: FileDialog,
    documents: vrs_app::Documents,
    message: String,
    preedit: String,
    startup: Option<std::time::Instant>,
    timings: bool,
    input_at: Option<std::time::Instant>,
}

#[cfg(test)]
mod tests;
