//! Un único despacho de acciones para los adaptadores de escritorio.
use crate::{Documents, Error, Intent, Outcome};
use vrs_commands::Action;
use vrs_workspace::{TabScope, Workspace};

#[must_use]
pub enum Dispatch {
    Document(Outcome),
    Edited,
    Group { reveal: bool },
    Interface(Action),
}

impl Documents {
    pub fn action(&mut self, tabs: &mut Workspace, action: Action) -> Result<Dispatch, Error> {
        use Action::*;
        self.ready()?;
        if let Some(command) = action.edit_command() {
            tabs.execute(command).map_err(Error::Command)?;
            return Ok(Dispatch::Edited);
        }
        let intent = match action {
            New => Intent::New,
            Open => Intent::Open,
            Save => Intent::Save,
            SaveAs => Intent::SaveAs,
            Close => Intent::CloseTab(tabs.active()),
            // VRS abre una ventana por proceso. Ambas salidas deben pasar
            // por la misma confirmación de todos los documentos modificados.
            CloseWindow | Quit => Intent::CloseWindow,
            Split => {
                tabs.split();
                return Ok(Dispatch::Group { reveal: true });
            }
            NextEditor | PreviousEditor | NextEditorInGroup | PreviousEditorInGroup => {
                let scope = if matches!(action, NextEditorInGroup | PreviousEditorInGroup) {
                    TabScope::Group
                } else {
                    TabScope::Window
                };
                if matches!(action, NextEditor | NextEditorInGroup) {
                    tabs.next_editor(scope);
                } else {
                    tabs.previous_editor(scope);
                }
                return Ok(Dispatch::Group { reveal: false });
            }
            GroupOne | GroupTwo => {
                if let Some(group) = tabs.groups().get(usize::from(action == GroupTwo)) {
                    tabs.focus_group(group.id());
                    return Ok(Dispatch::Group { reveal: false });
                }
                return Ok(Dispatch::Interface(action));
            }
            _ => return Ok(Dispatch::Interface(action)),
        };
        self.dispatch(tabs, intent).map(Dispatch::Document)
    }
}
