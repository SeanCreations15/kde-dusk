// Rust owns the profile lifecycle. Qt handles rendering and input.
use std::{
    env,
    ffi::{c_char, CStr},
    fs, io,
    io::Write,
    os::unix::fs::OpenOptionsExt,
    path::PathBuf,
    process::Command,
};
extern "C" {
    fn show(
        schema: *const u8,
        n: usize,
        profile: *const u8,
        m: usize,
        save: extern "C" fn(*const c_char) -> bool,
        smoke: bool,
    ) -> i32;
}
fn home() -> PathBuf {
    PathBuf::from(env::var_os("HOME").unwrap())
}
fn profile() -> PathBuf {
    env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| home().join(".config"))
        .join("kde-dusk/profile.json")
}
fn save_profile(data: &[u8]) -> io::Result<()> {
    let target = profile();
    fs::create_dir_all(target.parent().unwrap())?;
    let tmp = target.with_extension(format!("{}.tmp", std::process::id()));
    let mut f = fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&tmp)?;
    let result = (|| {
        f.write_all(data)?;
        f.sync_all()?;
        let archive = env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
            .unwrap_or_else(|| home().join(".local/share"))
            .join("kde-dusk/editor.pyz");
        let check = Command::new("python3")
            .args(["-I", "-c", include_str!("validate.py")])
            .arg(archive)
            .arg(&tmp)
            .status()?;
        if !check.success() {
            return Err(io::Error::other("invalid profile"));
        }
        fs::rename(&tmp, &target)
    })();
    if result.is_err() {
        let _ = fs::remove_file(tmp);
    }
    result
}
extern "C" fn save(data: *const c_char) -> bool {
    // SAFETY: Qt passes a live, nul-terminated UTF-8 buffer for this call.
    let bytes = unsafe { CStr::from_ptr(data) }.to_bytes();
    match save_profile(bytes) {
        Ok(()) => true,
        Err(e) => {
            eprintln!("{e}");
            false
        }
    }
}
fn main() -> io::Result<()> {
    let schema = include_bytes!(env!("DUSK_SCHEMA"));
    let data = match fs::read(profile()) {
        Ok(d) => d,
        Err(e) if e.kind() == io::ErrorKind::NotFound => b"{}".to_vec(),
        Err(e) => return Err(e),
    };
    // SAFETY: buffers live for the entire synchronous Qt event loop.
    let code = unsafe {
        show(
            schema.as_ptr(),
            schema.len(),
            data.as_ptr(),
            data.len(),
            save,
            env::args().any(|s| s == "--smoke"),
        )
    };
    if code == 42 {
        Command::new(home().join(".local/bin/dusk-settings")).spawn()?;
    } else if code != 0 {
        std::process::exit(code)
    }
    Ok(())
}
