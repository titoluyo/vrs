use crate::view::ACCENT;
use eframe::egui::{self, RichText};
use std::path::{Path, PathBuf};
use vrs_editor::Editor;
use vrs_workspace::{DocumentId, Group, ViewId, Workspace};

pub fn title(tabs: &Workspace, id: DocumentId, editor: &Editor) -> String {
    editor
        .path()
        .and_then(Path::file_name)
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_else(|| {
            tabs.untitled_number(id)
                .map(|n| format!("Sin título {n}"))
                .unwrap_or_else(|| "Sin título".into())
        })
}

pub fn bar(ui: &mut egui::Ui, tabs: &Workspace, group: &Group, reveal: bool) -> Option<TabAction> {
    let mut action = None;
    egui::ScrollArea::horizontal()
        .id_salt("tabs")
        .show(ui, |ui| {
            ui.horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 2.;
                ui.set_height(30.);
                for &i in group.order() {
                    let Some(editor) = tabs.editor(i.document()) else {
                        continue;
                    };
                    ui.push_id(i, |ui| {
                        let mut title = title(tabs, i.document(), editor);
                        if editor.dirty() {
                            title.insert_str(0, "* ");
                        }
                        let mut label = RichText::new(title);
                        if group.preview() == Some(i) {
                            label = label.italics();
                        }
                        if i == group.current() {
                            label = label.color(ACCENT);
                        }
                        let response = ui.add(
                            egui::Button::new(label)
                                .min_size(egui::vec2(65., 29.))
                                .selected(i == group.current()),
                        );
                        if response.double_clicked() {
                            action = Some(TabAction::Pin(i));
                        } else if response.clicked() {
                            action = Some(TabAction::Select(i));
                        }
                        if reveal && i == group.current() {
                            response.scroll_to_me(None);
                        }
                        if response.middle_clicked()
                            || ui
                                .small_button("×")
                                .on_hover_text("Cerrar pestaña")
                                .clicked()
                        {
                            action = Some(TabAction::Close(i));
                        }
                        if let Some(path) = editor.path() {
                            response.on_hover_text(path.display().to_string());
                        }
                    });
                    ui.separator();
                }
                if ui.button("+").on_hover_text("Nuevo archivo").clicked() {
                    action = Some(TabAction::New);
                }
            });
        });

    action
}

pub enum TabAction {
    Select(ViewId),
    Pin(ViewId),
    Close(ViewId),
    New,
}

#[derive(Default)]
pub struct Explorer {
    pub visible: bool,
    pub project: vrs_app::project::Project,
}

pub enum TreeAction {
    Folder,
    Refresh,
    Toggle(PathBuf),
    Open(PathBuf, bool),
}

impl Explorer {
    pub fn show(&self, ui: &mut egui::Ui, current: Option<&Path>) -> Option<TreeAction> {
        let mut action = None;
        ui.spacing_mut().item_spacing.y = 0.;
        ui.horizontal(|ui| {
            ui.set_height(35.);
            ui.label(RichText::new("EXPLORADOR").small().strong().color(ACCENT));
            if ui.small_button("Carpeta…").clicked() {
                action = Some(TreeAction::Folder);
            }
            if ui.small_button("↻").on_hover_text("Actualizar").clicked() {
                action = Some(TreeAction::Refresh);
            }
        });
        let Some(root) = self.project.root() else {
            ui.label("Abre una carpeta para explorar el proyecto.");
            return action;
        };
        ui.horizontal(|ui| {
            ui.set_height(22.);
            ui.strong(
                root.file_name()
                    .unwrap_or(root.as_os_str())
                    .to_string_lossy()
                    .to_uppercase(),
            )
            .on_hover_text(root.display().to_string());
        });
        let rows = self.project.rows();
        egui::ScrollArea::both().show_rows(ui, 22., rows.len(), |ui, range| {
            for (depth, item) in &rows[range] {
                ui.horizontal(|ui| {
                    ui.set_height(22.);
                    ui.add_space(*depth as f32 * 14.);
                    let prefix = if !item.is_dir() {
                        "    "
                    } else if self.project.expanded(item.path()) {
                        "− "
                    } else {
                        "+ "
                    };
                    let name = item
                        .path()
                        .file_name()
                        .unwrap_or_default()
                        .to_string_lossy();
                    let label = format!("{prefix}{name}");
                    let selected = current == Some(item.path());
                    let (rect, response) = ui.allocate_exact_size(
                        egui::vec2(ui.available_width(), 22.),
                        egui::Sense::click(),
                    );
                    response.widget_info(|| {
                        egui::WidgetInfo::selected(
                            egui::WidgetType::SelectableLabel,
                            ui.is_enabled(),
                            selected,
                            &label,
                        )
                    });
                    let fill = if selected {
                        ui.visuals().selection.bg_fill
                    } else if response.hovered() {
                        egui::Color32::from_gray(42)
                    } else {
                        egui::Color32::TRANSPARENT
                    };
                    ui.painter().rect_filled(rect, 0., fill);
                    ui.painter()
                        .with_clip_rect(rect.intersect(ui.clip_rect()))
                        .text(
                            rect.left_center() + egui::vec2(12., 0.),
                            egui::Align2::LEFT_CENTER,
                            &label,
                            egui::FontId::proportional(13.),
                            egui::Color32::from_gray(204),
                        );
                    let response = response.on_hover_text(item.path().display().to_string());
                    if response.clicked() {
                        action = Some(if item.is_dir() {
                            TreeAction::Toggle(item.path().to_owned())
                        } else {
                            TreeAction::Open(item.path().to_owned(), !response.double_clicked())
                        });
                    }
                });
            }
        });
        action
    }
}
