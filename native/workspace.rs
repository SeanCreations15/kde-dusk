use dusk::*;
use serde_json::{json, Value as V};
use std::{fs, path::Path};

fn config(k: &str, value: Option<&V>) -> Result<V> {
    let target = &SCHEMA["targets"][k];
    let mut args = vec![
        "--file",
        target[0].as_str().ok_or("Unknown desktop key")?,
        "--group",
        target[1].as_str().unwrap(),
        "--key",
        k,
    ];
    if let Some(v) = value {
        args.push("--notify");
        if v.is_null() {
            args.push("--delete")
        } else {
            args.extend(["--", v.as_str().ok_or("Expected string")?])
        }
        cmd("kwriteconfig6", &args)?;
        if config(k, None)? != *v {
            return Err(format!("Failed to verify {k}").into());
        }
        return Ok(V::Null);
    }
    args.extend(["--default", "__DUSK_ABSENT__"]);
    let raw = cmd("kreadconfig6", &args)?;
    Ok(if raw == "__DUSK_ABSENT__" {
        V::Null
    } else {
        json!(raw)
    })
}
pub fn inspect(page: &str) -> Result<V> {
    let mut out = json!({});
    if !SCHEMA["pages"][page].is_array() {
        return Err("Invalid section".into());
    }
    for f in rows(page) {
        let k = f[0].as_str().unwrap();
        let raw = config(k, None)?;
        if let Some(s) = raw.as_str() {
            out[k] = if f[2].is_string() {
                raw
            } else {
                serde_json::from_str(s)?
            };
        }
    }
    let checked = validate(json!({"desktopChanges":out}))?;
    Ok(checked["desktopChanges"].clone())
}
pub fn plan(data: &V, restore: Option<&Path>) -> Result<V> {
    let mut changes = json!({});
    let mut desired = json!({});
    if let Some(p) = restore {
        desired = read(p)?;
    } else {
        for (k, v) in data["desktopChanges"].as_object().unwrap() {
            desired[k] = if v.is_string() {
                v.clone()
            } else {
                json!(v.to_string())
            };
        }
    }
    for (k, v) in desired.as_object().ok_or("Invalid snapshot")? {
        if !v.is_null()
            && !v
                .as_str()
                .is_some_and(|s| s.len() < 128 && !s.chars().any(char::is_control))
        {
            return Err("Invalid snapshot value".into());
        }
        let old = config(k, None)?;
        if old != *v {
            changes[k] = json!([old, v]);
        }
    }
    Ok(changes)
}
pub fn commit(changes: &V) -> Result<String> {
    let items = changes.as_object().ok_or("Expected changes")?;
    if items.is_empty() {
        return Ok("No changes".into());
    }
    let mut backup = json!({});
    for (k, pair) in items {
        if config(k, None)? != pair[0] {
            return Err("Settings changed. Review again.".into());
        }
        backup[k] = pair[0].clone();
    }
    let dest = state().join(format!("workspace/{}.json", stamp()));
    write(&dest, &backup)?;
    let mut done = Vec::new();
    for (k, pair) in items {
        done.push(k);
        if let Err(e) = config(k, Some(&pair[1])) {
            for key in done.iter().rev() {
                let _ = config(key, Some(&backup[key.as_str()]));
            }
            return Err(format!("{e}. Rollback attempted. Backup {}", dest.display()).into());
        }
    }
    let _ = qdbus(&["org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"]);
    Ok(format!(
        "Applied {} settings. Some require signing in again. Backup {}",
        items.len(),
        dest.display()
    ))
}
pub fn colours(data: &V) -> Result<String> {
    let base = fs::read_to_string("/usr/share/color-schemes/BreezeDark.colors")?;
    let name = format!("Dusk{}", stamp());
    let mut group = "";
    let mut scheme = String::new();
    for line in base.lines() {
        if line.starts_with('[') {
            group = line.trim_matches(['[', ']']);
        }
        let (key, _) = line.split_once('=').unwrap_or(("", ""));
        let role = group.strip_prefix("Colors:").unwrap_or("");
        let color = match key {
            "BackgroundNormal" if matches!(role, "Window" | "View" | "Button" | "Selection") => {
                role
            }
            "BackgroundAlternate" if role == "View" => "Alternate",
            "ForegroundNormal" if role == "Selection" => "SelectedText",
            "ForegroundNormal" if matches!(role, "Window" | "View" | "Button") => "Text",
            "DecorationFocus" => "Focus",
            "DecorationHover" => "Hover",
            "ForegroundLink" => "Link",
            _ => "",
        };
        if group == "General" && matches!(key, "Name" | "ColorScheme") {
            scheme.push_str(&format!("{key}={name}"))
        } else if group == "General" && key.starts_with("Name[") {
            continue;
        } else if !role.is_empty() && !color.is_empty() {
            let hex = data[color].as_str().unwrap();
            let rgb = [1, 3, 5]
                .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap().to_string())
                .join(",");
            scheme.push_str(&format!("{key}={rgb}"));
        } else {
            scheme.push_str(line)
        }
        scheme.push('\n');
    }
    let path = xdg("XDG_DATA_HOME", ".local/share").join(format!("color-schemes/{name}.colors"));
    atomic(&path, scheme.as_bytes())?;
    cmd("plasma-apply-colorscheme", &[&name])?;
    Ok(format!("Activated {name}"))
}
