#![forbid(unsafe_code)]
//! IME sintético para el compositor privado de la prueba de Wayland.
use serde_json::json;
use std::{
    env,
    error::Error,
    io::{self, BufRead, Write},
};
use wayland_client::{
    Connection, Dispatch, QueueHandle, delegate_noop,
    globals::{GlobalListContents, registry_queue_init},
    protocol::{wl_registry, wl_seat::WlSeat},
};
use wayland_protocols_misc::zwp_input_method_v2::client::{
    zwp_input_method_manager_v2::ZwpInputMethodManagerV2,
    zwp_input_method_v2::{Event, ZwpInputMethodV2},
};

#[derive(Default)]
struct Probe {
    active: bool,
    unavailable: bool,
    serial: u32,
    surrounding: Option<(String, u32, u32)>,
}

delegate_noop!(Probe: ignore WlSeat);
delegate_noop!(Probe: ignore ZwpInputMethodManagerV2);

impl Dispatch<wl_registry::WlRegistry, GlobalListContents> for Probe {
    fn event(
        _: &mut Self,
        _: &wl_registry::WlRegistry,
        _: wl_registry::Event,
        _: &GlobalListContents,
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<ZwpInputMethodV2, ()> for Probe {
    fn event(
        state: &mut Self,
        _: &ZwpInputMethodV2,
        event: Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        match event {
            Event::Activate => {
                state.active = true;
                state.surrounding = None;
            }
            Event::Deactivate => {
                state.active = false;
                state.surrounding = None;
            }
            Event::Unavailable => state.unavailable = true,
            Event::SurroundingText {
                text,
                cursor,
                anchor,
            } => {
                state.surrounding = Some((text, cursor, anchor));
            }
            Event::Done => state.serial = state.serial.wrapping_add(1),
            _ => {}
        }
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    if env::var("VRS_PRIVATE_XVFB").as_deref() != Ok("1") || env::var_os("DISPLAY").is_some() {
        return Err("Se requiere la sesión privada de prueba".into());
    }
    let conn = Connection::connect_to_env()?;
    let (globals, mut events) = registry_queue_init::<Probe>(&conn)?;
    let qh = events.handle();
    let seat: WlSeat = globals.bind(&qh, 1..=1, ())?;
    let manager: ZwpInputMethodManagerV2 = globals.bind(&qh, 1..=1, ())?;
    let ime = manager.get_input_method(&seat, &qh, ());
    let mut state = Probe::default();
    let mut stdout = io::stdout().lock();
    for command in io::stdin().lock().lines() {
        let cmd = command?;
        events.roundtrip(&mut state)?;
        if state.unavailable {
            return Err("Método de entrada no disponible".into());
        }
        if cmd != "query" {
            if !state.active {
                return Err("No hay un editor activo".into());
            }
            match cmd.as_str() {
                "preedit" => ime.set_preedit_string("日".into(), 3, 3),
                "cancel" => ime.set_preedit_string(String::new(), 0, 0),
                "commit" => ime.commit_string("曰".into()),
                "amend" => {
                    ime.delete_surrounding_text(4, 0);
                    ime.commit_string("月".into());
                }
                _ => return Err("Orden de prueba desconocida".into()),
            }
            ime.commit(state.serial);
            events.roundtrip(&mut state)?;
        }
        let reply =
            json!({"active":state.active,"context":state.surrounding,"serial":state.serial});
        writeln!(stdout, "{reply}")?;
        stdout.flush()?;
    }
    ime.destroy();
    manager.destroy();
    conn.flush()?;
    Ok(())
}
