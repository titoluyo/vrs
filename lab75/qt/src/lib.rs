#![deny(unsafe_code)]
#[expect(unsafe_code, reason = "CXX generates the extern Rust boundary")]
mod bridge {
    struct Scene(lab_common::Scene);

    // SAFETY: only CXX-generated ABI shims. Rust owns Scene and returns owned values.
    #[cxx::bridge]
    mod ffi {
        struct Cell {
            x: i32,
            y: i32,
            w: i32,
            h: i32,
            bg: u32,
            fg: u32,
            text: String,
            mono: bool,
        }

        extern "Rust" {
            type Scene;
            fn load() -> Result<Box<Scene>>;
            fn apply(scene: &mut Scene, key: &str) -> Result<bool>;
            fn cells(scene: &Scene) -> Vec<Cell>;
        }
    }
    fn load() -> Result<Box<Scene>, lab_common::Error> {
        Ok(Box::new(Scene(lab_common::Scene::open()?)))
    }
    fn apply(scene: &mut Scene, key: &str) -> Result<bool, lab_common::Error> {
        scene.0.key(key)
    }
    fn cells(scene: &Scene) -> Vec<ffi::Cell> {
        scene
            .0
            .parts()
            .into_iter()
            .map(|p| {
                let [x, y, w, h] = p.bounds;
                ffi::Cell {
                    x,
                    y,
                    w,
                    h,
                    bg: p.bg,
                    fg: p.fg,
                    text: p.text,
                    mono: p.mono,
                }
            })
            .collect()
    }
}
