#![forbid(unsafe_code)]
use lab_common::Scene;
use slint::{Color, ComponentHandle};

use lab_slint::{Bench, Block};

fn rgb(value: u32) -> Color {
    let [_, r, g, b] = value.to_be_bytes();
    Color::from_rgb_u8(r, g, b)
}

fn refresh(ui: &Bench, scene: &Scene) {
    let blocks = scene
        .parts()
        .into_iter()
        .map(|p| {
            let [left, top, w, h] = p.bounds;
            Block {
                left,
                top,
                w,
                h,
                bg: rgb(p.bg),
                fg: rgb(p.fg),
                label: p.text.into(),
                mono: p.mono,
            }
        })
        .collect::<Vec<_>>();
    ui.set_blocks(slint::ModelRc::new(slint::VecModel::from(blocks)));
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let ui = Bench::new()?;
    let scene = Scene::open()?;
    refresh(&ui, &scene);
    // Slint requires Fn. The callback exclusively owns the model on the UI thread.
    let scene = std::cell::RefCell::new(scene);
    let weak = ui.as_weak();
    ui.on_command(move |key| {
        let Some(ui) = weak.upgrade() else { return };
        let result = scene.borrow_mut().key(key.as_str());
        match result {
            Ok(true) => refresh(&ui, &scene.borrow()),
            Ok(false) => {}
            Err(error) => eprintln!("{error}"),
        }
    });
    ui.run()?;
    Ok(())
}
