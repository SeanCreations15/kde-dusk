use std::{env, fs, path::PathBuf, process::Command};
fn main() {
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    for file in ["Main.qml", "qt.cpp"] {
        println!("cargo:rerun-if-changed={file}");
    }
    let cpp = fs::read_to_string("qt.cpp").unwrap().replace(
        "#include_placeholder",
        &fs::read_to_string("Main.qml").unwrap(),
    );
    fs::write(out.join("qt.cpp"), cpp).unwrap();
    let flags = Command::new("pkg-config")
        .args(["--cflags", "Qt6Gui", "Qt6Quick", "Qt6Qml"])
        .output()
        .unwrap();
    assert!(
        flags.status.success(),
        "Install Qt6 GUI and QML development packages"
    );
    let obj = out.join("qt.o");
    assert!(Command::new("c++")
        .args(["-std=c++17", "-fPIC", "-Os"])
        .args(String::from_utf8(flags.stdout).unwrap().split_whitespace())
        .arg("-c")
        .arg(out.join("qt.cpp"))
        .arg("-o")
        .arg(&obj)
        .status()
        .unwrap()
        .success());
    println!("cargo:rustc-link-arg-bin=dusk-native={}", obj.display());
    for lib in ["Qt6Quick", "Qt6Qml", "Qt6Gui", "Qt6Core", "stdc++"] {
        println!("cargo:rustc-link-arg-bin=dusk-native=-l{lib}");
    }
}
