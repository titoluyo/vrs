#![forbid(unsafe_code)]
use gpui::{
    App, Bounds, Context, FocusHandle, KeyDownEvent, TitlebarOptions, Window, WindowBounds,
    WindowOptions, div, prelude::*, px, rgb, size,
};
use lab_common::Scene;

struct View {
    scene: Scene,
    focus: FocusHandle,
}

impl Render for View {
    fn render(&mut self, _: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        div()
            .relative()
            .size_full()
            .track_focus(&self.focus)
            .on_key_down(cx.listener(|view, event: &KeyDownEvent, _, cx| {
                match view.scene.key(&event.keystroke.key) {
                    Ok(true) => cx.notify(),
                    Ok(false) => {}
                    Err(error) => {
                        eprintln!("{error}");
                        cx.quit();
                    }
                }
            }))
            .children(self.scene.parts().into_iter().map(|part| {
                let [x, y, w, h] = part.bounds.map(|v| px(v as f32));
                div()
                    .absolute()
                    .left(x)
                    .top(y)
                    .w(w)
                    .h(h)
                    .bg(rgb(part.bg))
                    .text_color(rgb(part.fg))
                    .font_family(if part.mono {
                        "DejaVu Sans Mono"
                    } else {
                        "DejaVu Sans"
                    })
                    .text_size(px(if part.mono { 14. } else { 13. }))
                    .line_height(h)
                    .whitespace_nowrap()
                    .child(part.text)
            }))
    }
}

fn main() -> Result<(), lab_common::Error> {
    let scene = Scene::open()?;
    gpui_platform::application().run(move |cx: &mut App| {
        let bounds = Bounds::centered(None, size(px(1280.), px(800.)), cx);
        cx.open_window(
            WindowOptions {
                window_bounds: Some(WindowBounds::Windowed(bounds)),
                titlebar: Some(TitlebarOptions {
                    title: Some(env!("CARGO_PKG_NAME").into()),
                    ..Default::default()
                }),
                ..Default::default()
            },
            move |window, cx| {
                cx.new(|cx| {
                    let focus = cx.focus_handle();
                    window.focus(&focus, cx);
                    View { scene, focus }
                })
            },
        )
        .detach_and_log_err(cx);
        cx.activate(true);
    });
    Ok(())
}
