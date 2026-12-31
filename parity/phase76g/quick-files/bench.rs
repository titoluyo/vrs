#![forbid(unsafe_code)]
use std::{
    hint::black_box,
    path::{Path, PathBuf},
    time::Instant,
};
#[path = "../../../crates/services/src/files/ranking.rs"]
mod ranking;

fn main() {
    let mut paths: Vec<_> = (0..49999)
        .map(|i| PathBuf::from(format!("/p/src/dir{i:05}/quick_open.rs")))
        .collect();
    paths.push("/p/tools/qo".into());
    let root = Some(Path::new("/p"));
    println!("round,query,version,hits,microseconds");
    for i in 0..21 {
        for q in ["qo", "open", "zzzz"] {
            let mut cached = ranking::Filter::default();
            let mut fresh = ranking::Filter::default();
            drop(black_box(cached.matches(&paths[..49488], root, q)));
            for new in [i % 2 == 0, i % 2 != 0] {
                let filter = if new { &mut cached } else { &mut fresh };
                let start = Instant::now();
                let hits = black_box(filter.matches(black_box(&paths), root, q));
                let time = start.elapsed();
                if q == "qo" {
                    assert_eq!(hits[0].1, "tools/qo");
                    assert_eq!(ranking::highlights(&hits[0].1, q), vec![6..8]);
                }
                println!(
                    "{i},{q},{},{},{}",
                    if new { "cached" } else { "fresh" },
                    hits.len(),
                    time.as_micros()
                );
            }
            assert_eq!(
                cached.matches(&paths, root, q),
                fresh.matches(&paths, root, q)
            );
        }
    }
}
