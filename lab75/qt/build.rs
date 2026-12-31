#![forbid(unsafe_code)]
fn main() {
    cxx_build::bridge("src/lib.rs")
        .std("c++17")
        .compile("lab75");
    println!("cargo:rerun-if-env-changed=CARGO_TARGET_DIR");
    println!("cargo:rerun-if-changed=src/lib.rs");
}
