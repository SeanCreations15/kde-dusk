use serde_json::{json, Value as V};
use std::{
    env, fs,
    io::Write,
    os::unix::fs::OpenOptionsExt,
    path::{Path, PathBuf},
    process::Command,
    sync::LazyLock,
};
pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
pub static SCHEMA: LazyLock<V> =
    LazyLock::new(|| serde_json::from_str(include_str!("../schema.json")).unwrap());
pub fn home() -> PathBuf {
    env::var_os("HOME").expect("HOME is required").into()
}
pub fn xdg(key: &str, default: &str) -> PathBuf {
    env::var_os(key)
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| home().join(default))
}
pub fn profile() -> PathBuf {
    xdg("XDG_CONFIG_HOME", ".config").join("kde-dusk/profile.json")
}
pub fn state() -> PathBuf {
    home().join(".local/state/panel-sync")
}
pub fn read(path: &Path) -> Result<V> {
    Ok(serde_json::from_slice(&fs::read(path)?)?)
}
pub fn atomic(path: &Path, bytes: &[u8]) -> Result<()> {
    fs::create_dir_all(path.parent().ok_or("No directory")?)?;
    let tmp = path.with_extension(format!("{}.tmp", std::process::id()));
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&tmp)?;
    let res = (|| {
        file.write_all(bytes)?;
        file.sync_all()?;
        fs::rename(&tmp, path)
    })();
    if res.is_err() {
        let _ = fs::remove_file(tmp);
    }
    Ok(res?)
}
pub fn write(path: &Path, v: &V) -> Result<()> {
    atomic(path, &serde_json::to_vec_pretty(v)?)
}
pub fn cmd(bin: &str, args: &[&str]) -> Result<String> {
    let out = Command::new("timeout")
        .args(["20s", bin])
        .args(args)
        .output()?;
    if !out.status.success() {
        return Err(format!(
            "{bin} failed ({}): {}",
            out.status,
            String::from_utf8_lossy(&out.stderr)
        )
        .into());
    }
    Ok(String::from_utf8(out.stdout)?.trim_end().to_string())
}
pub fn rows(page: &str) -> &'static Vec<V> {
    SCHEMA["pages"][page].as_array().unwrap()
}
pub fn fields() -> Vec<&'static V> {
    SCHEMA["pages"]
        .as_object()
        .unwrap()
        .values()
        .flat_map(|a| a.as_array().unwrap())
        .collect()
}
pub fn validate(mut input: V) -> Result<V> {
    let mut data = SCHEMA["defaults"].clone();
    for (k, v) in input.as_object_mut().ok_or("Expected a profile")? {
        if data.get(k).is_none() {
            return Err(format!("Unknown option {k}").into());
        }
        data[k] = v.take();
    }
    if data["desktopChanges"]
        .as_object()
        .ok_or("Invalid desktop settings")?
        .keys()
        .any(|k| SCHEMA["targets"].get(k).is_none())
    {
        return Err("Unknown desktop option".into());
    }
    for row in fields() {
        let k = row[0].as_str().unwrap();
        let target = if SCHEMA["targets"].get(k).is_some() {
            &mut data["desktopChanges"]
        } else {
            &mut data
        };
        let Some(v) = target.get_mut(k) else { continue };
        let valid = match &row[2] {
            V::Bool(_) => v.is_boolean(),
            V::Number(n) => {
                let x = v.as_f64().ok_or("Expected number")?;
                if n.is_f64() {
                    *v = json!(x);
                }
                (n.is_f64() || v.is_i64())
                    && x >= row[3][0].as_f64().unwrap()
                    && x <= row[3][1].as_f64().unwrap()
                    && (k != "width" || (x * 10.).fract() == 0.)
            }
            V::String(s) => v.as_str().is_some_and(|t| {
                if let Some(choices) = row[3].as_array() {
                    choices.contains(v)
                } else if s.starts_with('#') {
                    t.len() == 7
                        && t.starts_with('#')
                        && t[1..].bytes().all(|c| c.is_ascii_hexdigit())
                } else {
                    !t.is_empty() && t.chars().count() <= 80 && !t.chars().any(char::is_control)
                }
            }),
            _ => false,
        };
        if !valid {
            return Err(format!("Invalid {k}").into());
        }
    }
    if !data["pins"].is_null() {
        let pins = data["pins"].as_array().ok_or("Invalid pins")?;
        for (i, p) in pins.iter().enumerate() {
            let id = p.as_str().ok_or("Invalid launcher")?;
            if i >= 128 || pins[..i].contains(p) || !valid_pin(id) {
                return Err(format!("Unsupported launcher {id}").into());
            }
        }
    }
    zones(&data)?;
    Ok(data)
}
pub fn valid_pin(id: &str) -> bool {
    matches!(
        id,
        "preferred://browser"
            | "preferred://filemanager"
            | "preferred://terminal"
            | "preferred://mailer"
    ) || id
        .strip_prefix("applications:")
        .and_then(|x| x.strip_suffix(".desktop"))
        .is_some_and(|x| {
            !x.is_empty()
                && id.len() <= 240
                && x.chars()
                    .all(|c| c.is_alphanumeric() || "._+-@".contains(c))
        })
}
pub fn zones(data: &V) -> Result<Vec<Vec<String>>> {
    let mut groups = vec![vec![], vec![], vec![]];
    for key in SCHEMA["widgets"].as_array().unwrap() {
        let k = key.as_str().unwrap();
        if data[k] == false || data[k] == "Hidden" {
            continue;
        }
        let i = match k {
            "clock" => match data[k].as_str() {
                Some("Left") => 0,
                Some("Centre") => 1,
                _ => 2,
            },
            "launcher" | "pager" | "tasks" | "windowlist" | "activitypager" | "appmenu" => 0,
            _ => 2,
        };
        if i == 0 && k == "clock" {
            groups[i].insert(0, k.to_string())
        } else {
            groups[i].push(k.to_string())
        }
    }
    let mut expected: Vec<_> = groups.clone().into_iter().flatten().collect();
    if expected.is_empty() {
        return Err("Keep at least one widget".into());
    }
    if data["zones"] != json!([]) {
        let configured: Vec<Vec<String>> = serde_json::from_value(data["zones"].clone())?;
        let mut actual: Vec<_> = configured.clone().into_iter().flatten().collect();
        expected.sort();
        actual.sort();
        if actual != expected
            || configured.len() != 3
            || configured
                .iter()
                .position(|g| g.iter().any(|k| k == "clock"))
                != groups.iter().position(|g| g.iter().any(|k| k == "clock"))
        {
            return Err("Widget positions disagree with visibility or clock".into());
        }
        groups = configured;
    }
    Ok(groups)
}
pub fn load() -> Result<V> {
    validate(if profile().exists() {
        read(&profile())?
    } else {
        json!({})
    })
}
#[test]
fn profiles() {
    for layout in SCHEMA["layouts"].as_object().unwrap().values() {
        validate(layout.clone()).unwrap();
    }
    assert_eq!(zones(&validate(json!({})).unwrap()).unwrap()[1], ["clock"]);
    for bad in [
        json!({"width":110}),
        json!({"zones":[[]]}),
        json!({"pins":["file:///bad"]}),
        json!({"desktopChanges":{"BlurStrength":100}}),
    ] {
        assert!(validate(bad).is_err());
    }
}
pub fn reconfigure() -> Result<()> {
    let conn = dbus::blocking::Connection::new_session()?;
    let proxy = conn.with_proxy("org.kde.KWin", "/KWin", std::time::Duration::from_secs(5));
    let _: () = proxy.method_call("org.kde.KWin", "reconfigure", ())?;
    Ok(())
}
pub fn eval(js: &str) -> Result<String> {
    let conn = dbus::blocking::Connection::new_session()?;
    let proxy = conn.with_proxy(
        "org.kde.plasmashell",
        "/PlasmaShell",
        std::time::Duration::from_secs(15),
    );
    let (text,): (String,) = proxy.method_call("org.kde.PlasmaShell", "evaluateScript", (js,))?;
    Ok(text)
}
pub fn query() -> Result<Vec<V>> {
    Ok(serde_json::from_str(&eval(include_str!("../query.js"))?)?)
}
pub fn task(w: &V) -> bool {
    matches!(
        w["type"].as_str(),
        Some("org.kde.plasma.icontasks" | "org.kde.plasma.taskmanager")
    )
}
pub fn pins(p: &V) -> Option<V> {
    let w = p["widgets"].as_array()?.iter().find(|w| task(w))?;
    let c = &w["config"];
    let g = &c["groups"]["General"]["keys"]["launchers"];
    let r = &c["keys"]["launchers"];
    let v = if g.is_null() { r } else { g };
    if v.is_array() {
        Some(v.clone())
    } else {
        v.as_str()
            .map(|s| json!(s.split(',').filter(|x| !x.is_empty()).collect::<Vec<_>>()))
    }
}
pub fn stamp() -> u128 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_nanos()
}
pub fn screens() -> Result<Vec<V>> {
    let outputs: V = serde_json::from_str(&cmd("kscreen-doctor", &["-j"])?)?;
    let mut list = Vec::new();
    for o in outputs["outputs"].as_array().ok_or("Missing outputs")? {
        if o["enabled"] != true || o["connected"] != true {
            continue;
        }
        if o["replicationSource"].as_i64().unwrap_or(0) > 0 {
            return Err("Mirrored outputs unsupported".into());
        }
        let m = o["modes"]
            .as_array()
            .ok_or("Missing modes")?
            .iter()
            .find(|m| {
                m["id"].to_string().trim_matches('"')
                    == o["currentModeId"].to_string().trim_matches('"')
            })
            .ok_or("Missing active mode")?;
        let mut w = m["size"]["width"].as_u64().ok_or("No width")?;
        let mut h = m["size"]["height"].as_u64().ok_or("No height")?;
        if matches!(o["rotation"].as_u64(), Some(2 | 8)) {
            std::mem::swap(&mut w, &mut h)
        }
        let scale = o["scale"].as_f64().unwrap_or(1.);
        if scale <= 0. || w == 0 || h == 0 {
            return Err("Invalid display geometry".into());
        }
        list.push(json!({"name":o["name"],"priority":o["priority"],"scale":scale,"pixels":w,"width":(w as f64/scale).round() as i64,"height":(h as f64/scale).round() as i64,"x":o["pos"]["x"],"y":o["pos"]["y"]}));
    }
    list.sort_by_key(|o| o["priority"].as_i64().unwrap_or(999));
    if list.is_empty() {
        return Err("No active displays".into());
    }
    Ok(list)
}
