use std::{env,fs,path::PathBuf,process::Command};

fn main() {
    println!("cargo:rerun-if-changed=generate_unicode.py");
    println!("cargo:rerun-if-env-changed=PATH");
    let manifest = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Cargo manifest path"));
    let run = |program: &str| Command::new(program)
        .args(["-I","-S","generate_unicode.py"]).current_dir(&manifest).output();
    let generated = match run("python") {
        Ok(o) => o,
        Err(e) if e.kind()==std::io::ErrorKind::NotFound =>
            run("python3").expect("Install Python 3 to generate Unicode tables"),
        Err(e) => panic!("Python table generator unavailable: {e}"),
    };
    assert!(generated.status.success(), "Python Unicode table generation failed");
    assert!(generated.stdout.len() <= 128*1024, "Generated table unexpectedly large");
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output path")).join("unicode.rs");
    fs::write(out,generated.stdout).expect("Write generated Rust Unicode table");
}
