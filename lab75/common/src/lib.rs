#![forbid(unsafe_code)]

pub use vrs_core::Error;
use vrs_core::{Document, Position};
pub struct Scene {
    doc: Document,
    sidebar: bool,
    panel: bool,
}

pub struct Part {
    pub bounds: [i32; 4],
    pub bg: u32,
    pub fg: u32,
    pub text: String,
    pub mono: bool,
}

const BASE: u32 = 0x181818;
const EDIT: u32 = 0x1f1f1f;
const FG: u32 = 0xcccccc;
const BLUE: u32 = 0x0078d4;

impl Scene {
    pub fn open() -> Result<Self, Error> {
        let path = std::env::var_os("VRS_FILE").ok_or(Error::InvalidTarget)?;
        Ok(Self::new(Document::open(path)?))
    }

    fn new(doc: Document) -> Self {
        doc.advance_index(8);
        Self {
            doc,
            sidebar: true,
            panel: false,
        }
    }

    pub fn key(&mut self, key: &str) -> Result<bool, Error> {
        match key {
            "x" => self.doc.insert(Position(0), "x")?,
            "z" => return Ok(self.doc.undo()),
            "b" => self.sidebar = !self.sidebar,
            "j" => self.panel = !self.panel,
            _ => return Ok(false),
        }
        Ok(true)
    }

    pub fn parts(&self) -> Vec<Part> {
        let mut parts = Vec::with_capacity(100);
        let mut add = |bounds, bg, fg, text: &str, mono| {
            parts.push(Part {
                bounds,
                bg,
                fg,
                text: text.into(),
                mono,
            })
        };
        add([0, 0, 1280, 800], BASE, FG, "", false);
        add(
            [43, 0, 370, 35],
            BASE,
            FG,
            "File    Edit    Selection    View    Go    Run    ...",
            false,
        );
        add([424, 6, 484, 24], 0x252526, FG, "  project", false);
        add([941, 6, 57, 24], BLUE, 0xffffff, " Sign In", false);
        for (i, t) in ["Files", "Find", "Git", "Run", "Ext"]
            .into_iter()
            .enumerate()
        {
            add([9, 41 + 44 * i as i32, 38, 32], BASE, FG, t, false);
        }
        if self.sidebar {
            add([61, 35, 280, 32], BASE, FG, "Explorer", false);
            add([61, 68, 280, 26], BASE, FG, "v project", false);
            add([68, 96, 260, 22], BASE, FG, ">  src", false);
            add([53, 118, 290, 22], 0x37373d, FG, "    ≡  a.txt", false);
            add([68, 140, 260, 22], BASE, FG, "≡  b.txt", false);
            add([61, 711, 280, 28], BASE, FG, "> Outline", false);
            add([61, 739, 280, 28], BASE, FG, "> Timeline", false);
        }
        let left = if self.sidebar { 352 } else { 48 };
        add([left, 35, 980 - left, 733], EDIT, FG, "", false);
        add([left + 86, 35, 894 - left, 33], 0x2b2b2b, FG, "", false);
        add([left + 14, 35, 72, 33], EDIT, FG, "≡  a.txt  ×", false);
        add([left + 24, 68, 220, 22], EDIT, FG, "≡  a.txt", false);
        add([908, 90, 9, 400], 0x555555, FG, "", false);
        add([966, 90, 13, 102], 0x424242, FG, "", false);
        let count = if self.panel { 26 } else { 35 };
        for (row, line) in self.doc.text().lines().take(count).enumerate() {
            let y = 90 + 19 * row as i32;
            add(
                [left + 28, y, 36, 19],
                EDIT,
                0x858585,
                &format!("{:2}", row + 1),
                true,
            );
            add(
                [left + 71, y, 480, 19],
                EDIT,
                FG,
                &line.chars().take(48).collect::<String>(),
                true,
            );
        }
        if self.panel {
            add([left, 590, 980 - left, 178], BASE, FG, "", false);
            add(
                [left + 12, 593, 480, 30],
                BASE,
                FG,
                "Problems     Output     Terminal",
                false,
            );
        }
        add([1001, 35, 260, 33], 0x2b2b2b, FG, "Chat", false);
        add([1076, 270, 180, 36], BASE, FG, "Build with Agent", false);
        add(
            [997, 506, 266, 132],
            0x2e353b,
            FG,
            "   Choose how you want to use Copilot.",
            false,
        );
        add(
            [997, 638, 266, 103],
            0x313131,
            FG,
            "   Chat with Copilot",
            false,
        );
        add(
            [890, 768, 380, 32],
            BASE,
            FG,
            "Ln 1     Spaces: 4    UTF-8    CRLF    Plain Text",
            false,
        );
        if self.doc.is_modified() {
            add([left, 35, 86, 3], BLUE, FG, "", false);
        }
        parts
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn replay() -> Result<(), Error> {
        let mut scene = Scene::new(Document::open("sample.txt")?);
        assert!(!scene.key("z")?);
        for key in ["x", "j", "b"] {
            assert!(scene.key(key)?);
        }
        assert!(
            scene
                .parts()
                .iter()
                .any(|p| p.text == "xé🌍" && p.bounds[0] == 119)
        );
        assert!(scene.panel);
        for key in ["b", "j", "z"] {
            assert!(scene.key(key)?);
        }
        assert_eq!(scene.doc.text(), include_str!("../sample.txt"));
        assert!(!scene.doc.is_modified());
        assert!(!scene.panel && scene.sidebar);
        Ok(())
    }
}
