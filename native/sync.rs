mod watch;
use dusk::*;
use serde_json::{json, Value as V};
use std::{env, fs, os::fd::AsRawFd, path::Path};

fn widget(name: &str) -> V {
    json!({"type":format!("org.kde.plasma.{name}"),"config":{"keys":{},"groups":{}},"trayConfig":null})
}
fn group(o: &V, pages: &[&str]) -> V {
    let mut keys = json!({});
    for page in pages {
        for field in rows(page) {
            let k = field[0].as_str().unwrap();
            keys[k] = match k {
                "wheelEnabled"
                | "showSeconds"
                | "middleClickAction"
                | "groupedTaskVisualization" => json!(field[3]
                    .as_array()
                    .unwrap()
                    .iter()
                    .position(|x| x == &o[k])
                    .unwrap()),
                "groupingStrategy" => json!((o[k] == true) as u8),
                _ => o[k].clone(),
            };
        }
    }
    json!({"keys":keys,"groups":{}})
}
fn preset(o: &V, source: &V) -> Result<V> {
    let g = zones(o)?;
    let mut order = g[0].clone();
    order.push("panelspacer".into());
    if !g[1].is_empty() {
        order.extend(g[1].clone());
        order.push("panelspacer".into())
    }
    order.extend(g[2].clone());
    let mut widgets = vec![];
    for k in order {
        let mut w = widget(SCHEMA["native"][&k].as_str().unwrap_or(&k));
        match k.as_str() {
            "launcher" => w = widget(&o["launcher"].as_str().unwrap().to_lowercase()),
            "clock" => {
                w = widget("digitalclock");
                w["config"]["groups"]["Appearance"] = group(o, &["Clock"]);
            }
            "tasks" => {
                w = widget(if o["tasks"] == "Icons" {
                    "icontasks"
                } else {
                    "taskmanager"
                });
                w["config"]["groups"]["General"] = group(o, &["Tasks", "Interaction"]);
                let list = if o["pins"].is_null() {
                    pins(source).or_else(|| read(&state().join("native-pins.json")).ok())
                } else {
                    Some(o["pins"].clone())
                };
                if let Some(p) = list {
                    w["config"]["keys"]["launchers"] = p.clone();
                    w["config"]["groups"]["General"]["keys"]["launchers"] = p;
                }
            }
            "tray" => {
                if let Some(old) = source["widgets"]
                    .as_array()
                    .and_then(|ws| ws.iter().find(|x| x["type"] == w["type"]))
                {
                    w = old.clone()
                }
            }
            _ => {}
        }
        w["index"] = json!(widgets.len());
        widgets.push(w);
    }
    Ok(
        json!({"widgets":widgets,"properties":{"location":o["edge"],"height":o["height"],"lengthMode":"custom","alignment":o["alignment"],"offset":o["offset"],"hiding":o["hiding"],"floating":o["floating"],"opacity":o["opacity"],"fixedWidthPercent":o["width"]}}),
    )
}
fn layout() -> Result<Vec<V>> {
    let mut list = screens()?;
    let mut geo: Vec<V> = serde_json::from_str(&eval(include_str!("geometry.js"))?)?;
    if geo.len() != list.len() {
        return Err("Display mapping is changing".into());
    }
    for output in &mut list {
        let matches: Vec<_> = geo
            .iter()
            .enumerate()
            .filter(|(_, g)| {
                ["x", "y", "width", "height"].iter().all(|k| {
                    (g[k].as_i64().unwrap_or(-999999) - output[k].as_i64().unwrap_or(999999)).abs()
                        <= 1
                })
            })
            .map(|(i, _)| i)
            .collect();
        if matches.len() != 1 {
            return Err("Ambiguous screen geometry".into());
        }
        let plasma = geo.remove(matches[0]);
        output["screen"] = plasma["screen"].clone();
        output["width"] = plasma["width"].clone();
    }
    Ok(list)
}
fn snapshot(p: &V) -> V {
    json!({"widgets":p["widgets"],"properties":p["properties"]})
}
fn equivalent(a: &V, b: &V) -> bool {
    if a == b {
        return true;
    }
    if let (Some(x), Some(y)) = (a.as_f64(), b.as_f64()) {
        return (x - y).abs() < 0.0001;
    }
    if let (Some(x), Some(y)) = (a.as_object(), b.as_object()) {
        return x.len() == y.len() && x.iter().all(|(k, v)| equivalent(v, &b[k]));
    }
    false
}
// Mirror apply.js (whole logical pixels) and query.js (tenths of a percent).
// Comparing the requested percentage directly rejects valid narrow panels.
fn structure(a: &V, b: &V, width: f64) -> bool {
    let (Some(x), Some(y)) = (a["widgets"].as_array(), b["widgets"].as_array()) else {
        return false;
    };
    let mut expected = b["properties"].clone();
    if let Some(percent) = expected["fixedWidthPercent"].as_f64() {
        let pixels = (width * percent / 100.).round();
        expected["fixedWidthPercent"] = json!((1000. * pixels / width).round() / 10.);
    }
    equivalent(&a["properties"], &expected)
        && x.len() == y.len()
        && x.iter().zip(y).all(|(i, j)| i["type"] == j["type"])
}
fn apply(id: &V, p: &V) -> Result<()> {
    let id = id.as_u64().ok_or("Invalid panel ID")?;
    eval(&format!(
        "var profile={}; var destinationIds=[{id}];\n{}",
        snapshot(p),
        include_str!("apply.js")
    ))?;
    Ok(())
}
fn active(raw: &[V], outputs: &[V]) -> Result<Vec<V>> {
    let mut panels = vec![];
    for o in outputs {
        let mut found = raw.iter().filter(|p| p["screen"] == o["screen"]);
        if let Some(p) = found.next() {
            if found.next().is_some() {
                return Err("Multiple panels on one display. No changes made.".into());
            }
            panels.push(p.clone());
        }
    }
    Ok(panels)
}
fn source<'a>(panels: &'a [V], previous: &V) -> &'a V {
    let changes: Vec<_> = panels
        .iter()
        .filter(|p| {
            let old = &previous["screens"][p["screen"].to_string()];
            !old.is_null() && !equivalent(&snapshot(p), old)
        })
        .collect();
    if !changes.is_empty() && changes.iter().all(|p| snapshot(p) == snapshot(changes[0])) {
        changes[0]
    } else {
        &panels[0]
    }
}
// Both launcher locations exist in Plasma. A single edit can touch either,
// including replacing a previously nonempty list with an empty list.
fn reconcile_pins(common: &mut V, old: &V) {
    let Some(widgets) = common["widgets"].as_array_mut() else {
        return;
    };
    for w in widgets.iter_mut().filter(|w| task(w)) {
        let config = &mut w["config"];
        let root = &config["keys"]["launchers"];
        let general = &config["groups"]["General"]["keys"]["launchers"];
        if root.is_null() && general.is_null() {
            continue;
        }
        let previous = old["widgets"]
            .as_array()
            .and_then(|ws| ws.iter().find(|x| task(x)));
        let root_edited = previous.is_some_and(|p| {
            let tree = &p["config"];
            tree["keys"]["launchers"] != *root
                && tree["groups"]["General"]["keys"]["launchers"] == *general
        });
        let value = if general.is_null() || (!root.is_null() && root_edited) {
            root
        } else {
            general
        }
        .clone();
        if config["groups"]["General"].is_null() {
            config["groups"]["General"] = json!({"keys":{},"groups":{}});
        }
        config["groups"]["General"]["keys"]["launchers"] = value.clone();
        config["keys"]["launchers"] = value;
    }
}
fn transaction(action: &str, path: Option<&str>, dry: bool) -> Result<()> {
    let root = state();
    fs::create_dir_all(&root)?;
    let lock = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(root.join("sync.lock"))?;
    // SAFETY: this descriptor remains open for the transaction.
    if unsafe { libc::flock(lock.as_raw_fd(), libc::LOCK_EX) } != 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    let outputs = layout()?;
    let raw = query()?;
    let before = active(&raw, &outputs)?;
    if before
        .iter()
        .any(|p| !p["id"].is_u64() || !p["widgets"].is_array() || !p["properties"].is_object())
    {
        return Err("Invalid Plasma snapshot".into());
    }
    if before.is_empty() {
        return Err("No source panel".into());
    }
    let missing: Vec<_> = outputs
        .iter()
        .filter(|o| !before.iter().any(|p| p["screen"] == o["screen"]))
        .map(|o| o["screen"].clone())
        .collect();
    if !missing.is_empty() && (action != "once" || raw.len() != before.len()) {
        return Err("Panel missing or detached. Check screen assignments.".into());
    }
    let last = root.join("panels.json");
    let previous = if last.exists() { read(&last)? } else { V::Null };
    if !previous.is_null() && previous["version"] != 1 && previous["version"] != 2 {
        return Err("Unknown panel state version".into());
    }
    let src = source(&before, &previous);
    if action == "once"
        && src["widgets"].as_array().unwrap().is_empty()
        && before
            .iter()
            .any(|p| !p["widgets"].as_array().unwrap().is_empty())
    {
        return Err("Waiting for source widgets before synchronising".into());
    }
    if action == "once"
        && missing.is_empty()
        && before
            .iter()
            .all(|p| snapshot(p) == previous["screens"][p["screen"].to_string()])
    {
        println!("Panel snapshots unchanged");
        return Ok(());
    }
    let mut targets = vec![];
    let mut common = snapshot(src);
    reconcile_pins(&mut common, &previous["screens"][src["screen"].to_string()]);
    if matches!(action, "check" | "apply") {
        let o = if let Some(path) = path {
            validate(read(Path::new(path))?)?
        } else {
            load()?
        };
        common = preset(&o, &before[0])?;
        for output in &outputs {
            let logical = output["width"].as_f64().unwrap();
            let width = (logical * o["width"].as_f64().unwrap() / 100.).round();
            if o["offset"].as_f64().unwrap() * (if o["alignment"] == "center" { 2. } else { 1. })
                > logical - width
            {
                return Err("Panel offset outside display".into());
            }
            println!(
                "{} · {width} logical px",
                output["name"].as_str().unwrap_or("Display")
            );
        }
    }
    if action == "restore" {
        let saved = read(Path::new(path.ok_or("Expected snapshot path")?))?;
        let saved = saved.as_array().ok_or("Invalid backup")?;
        if saved.len() != before.len() {
            return Err("Panel count changed".into());
        }
        for p in &before {
            let old = saved
                .iter()
                .find(|b| {
                    b["id"] == p["id"] && b["widgets"].is_array() && b["properties"].is_object()
                })
                .ok_or("Snapshot panel IDs changed")?;
            targets.push((p["id"].clone(), snapshot(old)));
        }
    } else {
        for p in &before {
            if action != "once" || !equivalent(&snapshot(p), &common) {
                targets.push((p["id"].clone(), common.clone()))
            }
        }
    }
    if dry || action == "check" {
        println!(
            "Plan: {} updates, {} new panels",
            targets.len(),
            missing.len()
        );
        return Ok(());
    }
    let changed = !targets.is_empty() || !missing.is_empty();
    let mut created = Vec::<u64>::new();
    if changed {
        let backup = root
            .join(if action == "once" { "auto" } else { "dusk" })
            .join(format!("{}.json", stamp()));
        write(&backup, &json!(before))?;
        println!("Backup {}", backup.display());
        if action == "once" {
            let mut backups = fs::read_dir(root.join("auto"))?
                .flatten()
                .map(|x| x.path())
                .filter(|p| p.extension().is_some_and(|s| s == "json"))
                .collect::<Vec<_>>();
            backups.sort();
            for b in backups.iter().rev().skip(10) {
                fs::remove_file(b)?
            }
        }
        if let Some(list) = pins(&before[0]) {
            write(&root.join("native-pins.json"), &list)?;
        }
    }
    let result = (|| -> Result<()> {
        if !missing.is_empty() {
            created = serde_json::from_str(&eval(&format!(
                "var targetScreens={};{}",
                json!(missing),
                include_str!("create.js")
            ))?)?;
            if created.len() != missing.len() {
                return Err("Panel creation failed".into());
            }
            for id in &created {
                targets.push((json!(id), common.clone()))
            }
        }
        for (id, wanted) in &targets {
            apply(id, wanted)?
        }
        let after = if changed {
            active(&query()?, &outputs)?
        } else {
            before.clone()
        };
        if after.len() != outputs.len() {
            return Err("Panel topology changed".into());
        }
        for (id, wanted) in &targets {
            let p = after
                .iter()
                .find(|p| &p["id"] == id)
                .ok_or("Missing panel after write")?;
            let width = outputs
                .iter()
                .find(|o| o["screen"] == p["screen"])
                .and_then(|o| o["width"].as_f64())
                .ok_or("Missing display width")?;
            if !structure(p, wanted, width) || pins(wanted).is_some() && pins(wanted) != pins(p) {
                return Err("Panel verification failed".into());
            }
        }
        if changed && after.iter().any(|p| pins(p).is_some()) {
            if let Err(e) = cmd("kbuildsycoca6", &["--noincremental"]) {
                eprintln!("Launcher refresh: {e}")
            }
        }
        let mut next = json!({"version":2,"screens":{}});
        for p in &after {
            next["screens"][p["screen"].to_string()] = snapshot(p);
        }
        if next != previous {
            write(&last, &next)?
        }
        Ok(())
    })();
    if result.is_err() && changed {
        for p in &before {
            if targets.iter().any(|(id, _)| id == &p["id"]) {
                if let Err(e) = apply(&p["id"], p) {
                    eprintln!("Rollback failed: {e}")
                }
            }
        }
        if !created.is_empty() {
            eval(&format!(
                "var targetPanels={};{}",
                json!(created),
                include_str!("remove.js")
            ))?;
        }
    }
    result
}
fn run() -> Result<()> {
    let args: Vec<_> = env::args().skip(1).collect();
    let action = args.first().map(String::as_str).unwrap_or("status");
    match action{
 "watch"=>Ok(watch::run()?),
 "--version"=>{println!("Dusk {}",env!("CARGO_PKG_VERSION"));Ok(())},
 "doctor"|"status"=>{let outputs=layout()?;let panels=active(&query()?,&outputs)?;println!("{} displays, {} panels",outputs.len(),panels.len());transaction("once",None,true)},
 "once"|"apply"|"check"|"restore"=>transaction(action,args.get(1).filter(|s|!s.starts_with("--")).map(String::as_str),args.iter().any(|x|x=="--dry-run")),
 _=>Err("Usage: panel-sync watch | once [--dry-run] | status | doctor | check | apply | restore FILE".into())
 }
}
fn main() {
    if let Err(e) = run() {
        eprintln!("{e}");
        std::process::exit(1)
    }
}

#[test]
fn edited_screen_and_conflict() {
    let a = json!({"screen":0,"widgets":[],"properties":{"height":42}});
    let mut b = a.clone();
    b["screen"] = json!(1);
    let last = json!({"screens":{"0":snapshot(&a),"1":snapshot(&b)}});
    b["properties"]["height"] = json!(50);
    assert_eq!(source(&[a.clone(), b.clone()], &last)["screen"], 1);
    let mut c = a.clone();
    c["properties"]["height"] = json!(52);
    assert_eq!(source(&[c, b], &last)["screen"], 0);
}
#[test]
fn layouts_and_pins() {
    for o in SCHEMA["layouts"].as_object().unwrap().values() {
        let mut o = validate(o.clone()).unwrap();
        o["pins"] = json!([
            "preferred://browser",
            "applications:org.kde.dolphin.desktop"
        ]);
        let p = preset(&o, &V::Null).unwrap();
        if o["tasks"] != "Hidden" {
            assert_eq!(pins(&p), Some(o["pins"].clone()));
        }
        assert_eq!(p["properties"]["fixedWidthPercent"], o["width"]);
    }
}

#[test]
fn handles_root_pin_removal() {
    let o = validate(json!({"pins":["preferred://browser"]})).unwrap();
    let old = preset(&o, &V::Null).unwrap();
    let mut edited = old.clone();
    edited["widgets"][1]["config"]["keys"]["launchers"] = json!([]);
    reconcile_pins(&mut edited, &old);
    assert_eq!(pins(&edited), Some(json!([])));
}

#[test]
fn verify_fractional_width_on_each_output() {
    let wanted = json!({"widgets":[],"properties":{"fixedWidthPercent":89.7,"location":"top"}});
    let mut observed = wanted.clone();
    observed["properties"]["fixedWidthPercent"] = json!(89.6);
    assert!(structure(&observed, &wanted, 821.));
    assert!(!structure(&observed, &wanted, 1103.));
    observed["properties"]["location"] = json!("bottom");
    assert!(!structure(&observed, &wanted, 821.));
}
