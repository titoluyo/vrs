//! Prototipo de ventana independiente de eframe. Conserva los controles
//! para aislar los efectos del adaptador de entrada y del renderizador.
use crate::{App, create};
use eframe::egui::{self, Context, ViewportCommand, ViewportId};
use egui_wgpu::winit::Painter;
use std::{error::Error, num::NonZeroU32, sync::Arc, time::Instant};
use winit::{
    application::ApplicationHandler,
    dpi::LogicalSize,
    event::{ElementState, WindowEvent},
    event_loop::{ActiveEventLoop, ControlFlow, EventLoop, EventLoopProxy},
    keyboard::Key,
    window::{Window, WindowId},
};

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const ROOT: ViewportId = ViewportId::ROOT;
enum Wake {
    Access(accesskit_winit::Event),
    Draw(Instant),
}
impl From<accesskit_winit::Event> for Wake {
    fn from(event: accesskit_winit::Event) -> Self {
        Self::Access(event)
    }
}
struct Desktop {
    app: App,
    input: egui_winit::State,
    painter: Painter,
    window: Arc<Window>,
    ctx: Context,
}
impl Desktop {
    fn start(target: &ActiveEventLoop, proxy: EventLoopProxy<Wake>) -> Result<Self> {
        let window = Arc::new(
            target.create_window(
                Window::default_attributes()
                    .with_title("vrs")
                    .with_visible(false)
                    .with_inner_size(LogicalSize::new(1040., 720.))
                    .with_min_inner_size(LogicalSize::new(540., 340.)),
            )?,
        );
        let ctx = Context::default();
        let mut painter = pollster::block_on(Painter::new(
            ctx.clone(),
            Default::default(),
            1,
            None,
            false,
            false,
        ));
        pollster::block_on(painter.set_window(ROOT, Some(Arc::clone(&window))))?;
        if let Some(state) = painter.render_state() {
            let info: wgpu::AdapterInfo = state.adapter.get_info();
            eprintln!("wgpu {:?} · {}", info.backend, info.name);
        }
        let mut input = egui_winit::State::new(
            ctx.clone(),
            ROOT,
            target,
            Some(window.scale_factor() as f32),
            window.theme(),
            painter.max_texture_side(),
        );
        input.init_accesskit(&window, proxy.clone());
        ctx.set_request_repaint_callback(move |request| {
            if let Some(t) = Instant::now().checked_add(request.delay)
                && proxy.send_event(Wake::Draw(t)).is_err()
            {
                // La cola deja de aceptar repintados al cerrar la ventana.
            }
        });
        let mut app = create(&ctx);
        app.timings = false;
        window.set_visible(true);
        window.request_redraw();
        Ok(Self {
            app,
            input,
            painter,
            window,
            ctx,
        })
    }
    fn redraw(&mut self, target: &ActiveEventLoop) {
        let mut raw = self.input.take_egui_input(&self.window);
        egui_winit::update_viewport_info(
            raw.viewports.entry(ROOT).or_default(),
            &self.ctx,
            &self.window,
            false,
        );
        crate::input::normalize(&mut raw);
        let result = self.ctx.run(raw, |ctx| self.app.draw(ctx));
        self.input
            .handle_platform_output(&self.window, result.platform_output);
        if let Some(view) = result.viewport_output.get(&ROOT) {
            for command in &view.commands {
                match command {
                    ViewportCommand::Title(title) => self.window.set_title(title),
                    ViewportCommand::Close => target.exit(),
                    _ => {}
                }
            }
        }
        let meshes = self.ctx.tessellate(result.shapes, result.pixels_per_point);
        self.window.pre_present_notify();
        self.painter.paint_and_update_textures(
            ROOT,
            result.pixels_per_point,
            [0.09, 0.09, 0.09, 1.],
            &meshes,
            &result.textures_delta,
            vec![],
        );
    }
    fn input_event(&mut self, event: &WindowEvent) {
        // Conservar modificadores en el instante de pulsación, incluso si se
        // sueltan antes de pintar. egui-winit convertiría Mayús+X en Cut.
        let raw = self.input.egui_input_mut();
        let m = raw.modifiers;
        if let WindowEvent::KeyboardInput { event: key, .. } = event
            && key.state == ElementState::Pressed
            && m.command
            && m.shift
            && (matches!(&key.logical_key,Key::Character(ch) if ch.eq_ignore_ascii_case("x"))
                || key.physical_key == winit::keyboard::KeyCode::KeyX)
        {
            raw.events.push(egui::Event::Key {
                key: egui::Key::X,
                physical_key: Some(egui::Key::X),
                pressed: true,
                repeat: key.repeat,
                modifiers: m,
            });
            self.window.request_redraw();
        } else if self.input.on_window_event(&self.window, event).repaint {
            self.window.request_redraw();
        }
    }
}
struct Runner {
    proxy: EventLoopProxy<Wake>,
    desktop: Option<Desktop>,
    error: Option<Box<dyn Error>>,
    next: Option<Instant>,
}
impl ApplicationHandler<Wake> for Runner {
    fn resumed(&mut self, target: &ActiveEventLoop) {
        if self.desktop.is_none() {
            match Desktop::start(target, self.proxy.clone()) {
                Ok(desktop) => self.desktop = Some(desktop),
                Err(error) => {
                    self.error = Some(error);
                    target.exit();
                }
            }
        }
    }
    fn window_event(&mut self, target: &ActiveEventLoop, _id: WindowId, event: WindowEvent) {
        let Some(d) = &mut self.desktop else { return };
        match event {
            WindowEvent::CloseRequested => {
                if !d.app.blocked() {
                    d.app.request(&d.ctx, vrs_app::Intent::CloseWindow);
                }
                if d.app.documents.closing() {
                    target.exit();
                } else {
                    d.window.request_redraw();
                }
            }
            WindowEvent::RedrawRequested => d.redraw(target),
            WindowEvent::Resized(size) => {
                if let (Some(w), Some(h)) =
                    (NonZeroU32::new(size.width), NonZeroU32::new(size.height))
                {
                    d.painter.on_window_resized(ROOT, w, h);
                    d.window.request_redraw();
                }
                d.input_event(&event);
            }
            _ => d.input_event(&event),
        }
    }
    fn user_event(&mut self, _target: &ActiveEventLoop, event: Wake) {
        let Some(d) = &mut self.desktop else { return };
        match event {
            Wake::Draw(t) => self.next = Some(self.next.map_or(t, |n| n.min(t))),
            Wake::Access(event) => {
                use accesskit_winit::WindowEvent::*;
                match event.window_event {
                    InitialTreeRequested => d.ctx.enable_accesskit(),
                    ActionRequested(request) => d.input.on_accesskit_action_request(request),
                    AccessibilityDeactivated => d.ctx.disable_accesskit(),
                }
                d.window.request_redraw();
            }
        }
    }
    fn about_to_wait(&mut self, target: &ActiveEventLoop) {
        if let Some(t) = self.next
            && t <= Instant::now()
            && let Some(d) = &self.desktop
        {
            d.window.request_redraw();
            self.next = None;
        }
        target.set_control_flow(self.next.map_or(ControlFlow::Wait, ControlFlow::WaitUntil));
    }
}

pub fn run() -> Result<()> {
    let events = EventLoop::<Wake>::with_user_event().build()?;
    let mut runner = Runner {
        proxy: events.create_proxy(),
        desktop: None,
        error: None,
        next: None,
    };
    events.run_app(&mut runner)?;
    runner.error.map_or(Ok(()), Err)
}
