mod updates;
mod workspace;
use dusk::*;
use serde_json::{json, Value as V};
use std::{
    env,
    ffi::{c_char, CStr},
    io::Read,
    path::Path,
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
extern "C" fn save(data: *const c_char) -> bool {
    // SAFETY: Qt holds this UTF-8 buffer for the duration of the callback.
    let bytes = unsafe { CStr::from_ptr(data) }.to_bytes();
    let result =
        (|| -> Result<()> { write(&profile(), &validate(serde_json::from_slice(bytes)?)?) })();
    if let Err(e) = result {
        eprintln!("{e}");
        return false;
    }
    true
}
fn action(req: V) -> Result<V> {
    let op = req["op"].as_str().ok_or("Missing command")?;
    let arg = req["arg"].as_str().unwrap_or("");
    let path = Path::new(arg);
    match op {
        "import" => validate(read(path)?),
        "export" => {
            write(path, &validate(req["profile"].clone())?)?;
            Ok(json!("Profile exported"))
        }
        "read" => workspace::inspect(arg),
        "review" => workspace::plan(&validate(req["profile"].clone())?, None),
        "reviewRestore" => workspace::plan(&V::Null, Some(path)),
        "desktop" | "restoreDesktop" => {
            let changes = workspace::plan(
                &validate(req["profile"].clone())?,
                if op == "desktop" { None } else { Some(path) },
            )?;
            if changes != req["reviewed"] {
                return Err("Settings changed. Review again.".into());
            }
            Ok(json!(workspace::commit(&changes)?))
        }
        "colours" => Ok(json!(workspace::colours(&validate(
            req["profile"].clone()
        )?)?)),
        "screens" => screens().map(V::Array),
        "pins" => {
            let layout = eval(include_str!("geometry.js"))?;
            let geo: Vec<V> = serde_json::from_str(&layout)?;
            let outputs = screens()?;
            let first = &outputs[0];
            let primary = geo
                .iter()
                .find(|g| g["x"] == first["x"] && g["y"] == first["y"])
                .ok_or("Cannot find primary screen")?;
            let panels = query()?;
            let current = panels
                .iter()
                .find(|p| p["screen"] == primary["screen"])
                .and_then(pins)
                .ok_or("No explicit pins found")?;
            validate(json!({"pins":current}))?;
            Ok(current)
        }
        "modules" => Ok(json!(cmd("kcmshell6", &["--list"])?
            .lines()
            .map(str::trim)
            .filter(|x| !x.is_empty())
            .collect::<Vec<_>>())),
        "open" => {
            if arg.is_empty() {
                Command::new("systemsettings").spawn()?;
            } else {
                if !arg.starts_with("kcm")
                    || !arg
                        .bytes()
                        .all(|x| x.is_ascii_alphanumeric() || b"._-".contains(&x))
                {
                    return Err("Unknown module".into());
                }
                Command::new("kcmshell6")
                    .arg(arg)
                    .stdin(std::process::Stdio::null())
                    .stdout(std::process::Stdio::null())
                    .stderr(std::process::Stdio::null())
                    .spawn()?;
            }
            Ok(json!("Opened KDE settings"))
        }
        "updates" | "auto" | "rollback" => Ok(json!(updates::run(op, arg)?)),
        "check" | "apply" | "restore" | "doctor" => {
            let worker = env::current_exe()?.with_file_name("panel-sync");
            let mut command = Command::new(worker);
            command.arg(op);
            if op == "restore" {
                command.arg(path);
            }
            if matches!(op, "check" | "apply") && load()? != validate(req["profile"].clone())? {
                return Err("Saved profile changed. Save again.".into());
            }
            let out = command.output()?;
            let msg = format!(
                "{}{}",
                String::from_utf8_lossy(&out.stdout),
                String::from_utf8_lossy(&out.stderr)
            );
            if !out.status.success() {
                return Err(msg.into());
            }
            Ok(json!(msg.trim()))
        }
        _ => Err("Unsupported action".into()),
    }
}
fn run() -> Result<()> {
    let arg = env::args().nth(1).unwrap_or_default();
    if arg == "--action" {
        let mut input = String::new();
        std::io::stdin().read_to_string(&mut input)?;
        println!("{}", action(serde_json::from_str(&input)?)?);
        return Ok(());
    }
    if arg == "--auto" {
        updates::run("auto", "")?;
        return Ok(());
    }
    let mut schema = SCHEMA.clone();
    schema["version"] = json!(env!("CARGO_PKG_VERSION"));
    schema["automatic"] = json!(updates::enabled());
    schema["snapshots"] = json!(state());
    schema["apps"] = json!(apps());
    let schema = schema.to_string();
    let data = load()?.to_string();
    if arg != "--smoke" && updates::enabled() {
        Command::new(env::current_exe()?).arg("--auto").spawn()?;
    }
    // SAFETY: both strings live for the synchronous Qt event loop.
    let code = unsafe {
        show(
            schema.as_ptr(),
            schema.len(),
            data.as_ptr(),
            data.len(),
            save,
            arg == "--smoke",
        )
    };
    if code != 0 {
        std::process::exit(code)
    }
    Ok(())
}
fn apps() -> Vec<(String, String)> {
    let mut dirs = vec![xdg("XDG_DATA_HOME", ".local/share")];
    dirs.extend(env::split_paths(
        &env::var_os("XDG_DATA_DIRS").unwrap_or_else(|| "/usr/local/share:/usr/share".into()),
    ));
    let mut result = std::collections::BTreeMap::new();
    for dir in dirs {
        for file in std::fs::read_dir(dir.join("applications"))
            .into_iter()
            .flatten()
            .flatten()
        {
            let id = format!("applications:{}", file.file_name().to_string_lossy());
            if !valid_pin(&id) {
                continue;
            }
            if let Ok(text) = std::fs::read_to_string(file.path()) {
                let section = text.split("\n[").next().unwrap_or("");
                if !section
                    .lines()
                    .any(|x| matches!(x, "Hidden=true" | "NoDisplay=true"))
                    && section.lines().any(|x| x == "Type=Application")
                {
                    if let Some(name) = section.lines().find_map(|x| x.strip_prefix("Name=")) {
                        result.entry(id).or_insert(name.to_string());
                    }
                }
            }
        }
    }
    let mut apps: Vec<_> = result.into_iter().collect();
    apps.sort_by_key(|(_, s)| s.to_lowercase());
    apps
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1)
    }
}
