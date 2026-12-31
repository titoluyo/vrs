#![deny(unsafe_code)]
// SAFETY: Slint generates its vtable and its own local unsafe_code attribute.
// Only generated types are exported. No handwritten FFI or event handling here.
slint::slint! {
    #[edition = "1.19"]
    export struct Block {
        left: int, top: int, w: int, h: int,
        bg: color, fg: color, label: string, mono: bool,
    }
    export component Bench inherits Window {
        title: "lab-slint";
        width: 1280px;
        height: 800px;
        in property <[Block]> blocks;
        callback command(string);
        forward-focus: input;
        input := FocusScope {
            key-pressed(event) => {
                root.command(event.text);
                return accept;
            }
        }
        for block in root.blocks: Rectangle {
            x: block.left * 1px;
            y: block.top * 1px;
            width: block.w * 1px;
            height: block.h * 1px;
            background: block.bg;
            Text {
                width: parent.width;
                height: parent.height;
                vertical-alignment: center;
                text: block.label;
                color: block.fg;
                font-family: block.mono ? "DejaVu Sans Mono" : "DejaVu Sans";
                font-size: block.mono ? 14px : 13px;
            }
        }
    }
}
